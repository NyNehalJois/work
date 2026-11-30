from app.extensions import db
from app.models import (
    ActivityLog, Notification, Trainer, TrainingProgram, TrainingSession,
    User, Workspace, WorkspaceMember,
)
from datetime import date, time


def register(client, email="owner@example.com"):
    return client.post(
        "/register",
        data={
            "full_name": "Test Owner",
            "email": email,
            "password": "password123",
            "confirm_password": "password123",
        },
        follow_redirects=True,
    )


def test_registration_and_login(client, app):
    response = register(client)
    assert response.status_code == 200
    assert b"Your workspaces" in response.data

    client.get("/logout")
    response = client.post(
        "/login",
        data={"email": "owner@example.com", "password": "password123"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Create your first workspace" in response.data


def test_workspace_creation_and_role(client, app):
    register(client)
    response = client.post(
        "/workspaces/create",
        data={"name": "Test Academy", "workspace_type": "training_institute"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Test Academy" in response.data
    assert b"Welcome back" in response.data
    assert b"Coming up" in response.data

    with app.app_context():
        workspace = Workspace.query.filter_by(name="Test Academy").first()
        member = WorkspaceMember.query.filter_by(workspace_id=workspace.id).first()
        assert workspace.slug == "test-academy"
        assert member.role == "Owner"


def test_user_cannot_switch_to_unowned_workspace(client, app):
    register(client)
    with app.app_context():
        owner = User.query.filter_by(email="owner@example.com").first()
        workspace = Workspace(
            name="Private Workspace",
            workspace_type="corporate",
            slug="private-workspace",
            owner_id=owner.id,
        )
        db.session.add(workspace)
        db.session.commit()
        workspace_id = workspace.id

    client.get("/logout")
    register(client, "other@example.com")
    response = client.get(f"/workspaces/{workspace_id}/switch", follow_redirects=True)
    assert b"do not have access" in response.data


def test_trainer_crud_and_workspace_isolation(client, app):
    register(client)
    client.post(
        "/workspaces/create",
        data={"name": "Isolated Academy", "workspace_type": "training_institute"},
        follow_redirects=True,
    )
    response = client.post(
        "/trainers/create",
        data={
            "name": "Alex Trainer",
            "email": "alex@example.com",
            "phone": "123",
            "specialization": "Python",
            "qualifications": "MSc",
            "experience": "5 years",
            "status": "Active",
        },
        follow_redirects=True,
    )
    assert b"Alex Trainer" in response.data

    with app.app_context():
        trainer = Trainer.query.filter_by(email="alex@example.com").first()
        assert trainer is not None
        assert trainer.workspace_id is not None
        trainer_id = trainer.id

    client.get("/logout")
    register(client, "other@example.com")
    client.post(
        "/workspaces/create",
        data={"name": "Other Academy", "workspace_type": "corporate"},
        follow_redirects=True,
    )
    isolated = client.get(f"/trainers/{trainer_id}/edit")
    assert isolated.status_code == 404


def test_schedule_conflict_is_rejected(client, app):
    register(client)
    client.post(
        "/workspaces/create",
        data={"name": "Schedule Academy", "workspace_type": "corporate"},
        follow_redirects=True,
    )
    client.post(
        "/trainers/create",
        data={"name": "Sam Trainer", "email": "sam@example.com", "status": "Active"},
        follow_redirects=True,
    )
    client.post(
        "/programs/create",
        data={
            "name": "Leadership",
            "description": "Leadership course",
            "duration_hours": "12",
            "status": "Upcoming",
        },
        follow_redirects=True,
    )
    with app.app_context():
        trainer = Trainer.query.filter_by(email="sam@example.com").first()
        program = TrainingProgram.query.filter_by(name="Leadership").first()
        workspace = Workspace.query.filter_by(name="Schedule Academy").first()
        trainer_id = trainer.id
        program_id = program.id
        db.session.add(TrainingSession(
            workspace_id=workspace.id,
            program_id=program.id,
            trainer_id=trainer.id,
            title="Existing session",
            session_date=date(2026, 12, 1),
            start_time=time(10, 0),
            end_time=time(11, 0),
        ))
        db.session.commit()

    response = client.post(
        "/schedule/create",
        data={
            "title": "Overlapping session",
            "program_id": str(program_id),
            "trainer_id": str(trainer_id),
            "session_date": "2026-12-01",
            "start_time": "10:30",
            "end_time": "11:30",
            "location": "Room 1",
            "status": "Scheduled",
        },
        follow_redirects=True,
    )
    assert b"Scheduling conflict" in response.data


def test_csv_and_pdf_exports(client):
    register(client)
    client.post(
        "/workspaces/create",
        data={"name": "Report Academy", "workspace_type": "educational"},
        follow_redirects=True,
    )
    csv_response = client.get("/reports/export.csv")
    pdf_response = client.get("/reports/export.pdf")
    assert csv_response.status_code == 200
    assert csv_response.mimetype == "text/csv"
    assert pdf_response.status_code == 200
    assert pdf_response.mimetype == "application/pdf"


def test_dashboard_shows_upcoming_sessions_and_unread_notifications(client, app):
    register(client)
    client.post(
        "/workspaces/create",
        data={"name": "Dashboard Academy", "workspace_type": "training_institute"},
        follow_redirects=True,
    )
    with app.app_context():
        workspace = Workspace.query.filter_by(name="Dashboard Academy").first()
        owner = User.query.filter_by(email="owner@example.com").first()
        program = TrainingProgram(
            workspace_id=workspace.id,
            name="Python Foundations",
            status="Ongoing",
        )
        trainer = Trainer(
            workspace_id=workspace.id,
            name="Jamie Trainer",
            email="jamie@example.com",
        )
        db.session.add_all([program, trainer])
        db.session.flush()
        db.session.add(TrainingSession(
            workspace_id=workspace.id,
            program_id=program.id,
            trainer_id=trainer.id,
            title="Python kickoff",
            session_date=date.today(),
            start_time=time(10, 0),
            end_time=time(11, 0),
        ))
        db.session.add(ActivityLog(
            workspace_id=workspace.id,
            user_id=owner.id,
            action="Created program Python Foundations",
        ))
        db.session.add(Notification(
            workspace_id=workspace.id,
            user_id=owner.id,
            title="Welcome",
            message="Your workspace is ready.",
        ))
        db.session.commit()

    response = client.get("/")
    assert b"Python kickoff" in response.data
    assert b"Created program Python Foundations" in response.data
    assert b"notification-count" in response.data


def test_global_search_returns_workspace_scoped_results(client, app):
    register(client)
    client.post(
        "/workspaces/create",
        data={"name": "Search Academy", "workspace_type": "training_institute"},
        follow_redirects=True,
    )
    with app.app_context():
        workspace = Workspace.query.filter_by(name="Search Academy").first()
        db.session.add(Trainer(
            workspace_id=workspace.id,
            name="Riley Searchable",
            email="riley@example.com",
            specialization="Design",
            status="Active",
        ))
        db.session.commit()

    response = client.get("/search?q=Riley")
    assert response.status_code == 200
    assert response.json["results"][0]["title"] == "Riley Searchable"
    assert response.json["results"][0]["url"] == "/trainers"

    client.get("/logout")
    register(client, "other@example.com")
    client.post(
        "/workspaces/create",
        data={"name": "Private Search Academy", "workspace_type": "corporate"},
        follow_redirects=True,
    )
    response = client.get("/search?q=Riley")
    assert response.json["results"] == []
