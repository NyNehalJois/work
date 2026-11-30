from datetime import date
import csv
import io
import os
import uuid
from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for, Response, send_from_directory
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.extensions import db
from app.forms.management import (
    CohortForm, DepartmentForm, EvaluationForm, LearnerForm, ProgramForm,
    ResourceForm, SessionForm, TrainerForm,
)
from app.models import (
    ActivityLog, Attendance, Cohort, Department, Learner,
    LearningResource, Notification, PerformanceEvaluation, TrainingProgram, TrainingSession,
    ProgramLearner, ProgramTrainer,
    Trainer, Workspace, WorkspaceMember,
)


management_bp = Blueprint("management", __name__)


def active_workspace():
    workspace_id = session.get("active_workspace_id")
    workspace = db.session.get(Workspace, workspace_id) if workspace_id else None
    if not workspace:
        return None
    membership = WorkspaceMember.query.filter_by(
        workspace_id=workspace.id, user_id=current_user.id, is_active=True
    ).first()
    return workspace if membership else None


def can_manage():
    workspace = active_workspace()
    if not workspace:
        return False
    membership = WorkspaceMember.query.filter_by(
        workspace_id=workspace.id, user_id=current_user.id, is_active=True
    ).first()
    return membership and membership.role in ("Owner", "Admin", "Manager")


def log_action(workspace, action, entity_type=None, entity_id=None):
    db.session.add(ActivityLog(
        workspace_id=workspace.id, user_id=current_user.id, action=action,
        entity_type=entity_type, entity_id=entity_id,
    ))


@management_bp.route("/search")
@login_required
def search():
    workspace = active_workspace()
    query = request.args.get("q", "").strip()
    if not workspace:
        return jsonify({"results": [], "message": "Select a workspace to search."})
    if len(query) < 2:
        return jsonify({"results": []})

    pattern = f"%{query[:80]}%"
    results = []
    for trainer in Trainer.query.filter(
        Trainer.workspace_id == workspace.id,
        Trainer.status == "Active",
        db.or_(Trainer.name.ilike(pattern), Trainer.email.ilike(pattern)),
    ).order_by(Trainer.name).limit(4):
        results.append({
            "type": "Trainer",
            "title": trainer.name,
            "subtitle": trainer.specialization or trainer.email,
            "url": url_for("management.trainers"),
            "icon": "bi-person-badge",
        })
    for learner in Learner.query.filter(
        Learner.workspace_id == workspace.id,
        Learner.status == "Active",
        db.or_(Learner.name.ilike(pattern), Learner.email.ilike(pattern)),
    ).order_by(Learner.name).limit(4):
        results.append({
            "type": "Learner",
            "title": learner.name,
            "subtitle": learner.department or learner.email,
            "url": url_for("management.learners"),
            "icon": "bi-mortarboard",
        })
    for program in TrainingProgram.query.filter(
        TrainingProgram.workspace_id == workspace.id,
        TrainingProgram.name.ilike(pattern),
    ).order_by(TrainingProgram.name).limit(4):
        results.append({
            "type": "Program",
            "title": program.name,
            "subtitle": program.status,
            "url": url_for("management.program_detail", item_id=program.id),
            "icon": "bi-journal-text",
        })
    for item in TrainingSession.query.filter(
        TrainingSession.workspace_id == workspace.id,
        TrainingSession.title.ilike(pattern),
    ).order_by(TrainingSession.session_date.desc()).limit(4):
        results.append({
            "type": "Session",
            "title": item.title,
            "subtitle": item.session_date.strftime("%d %b %Y"),
            "url": url_for("management.attendance_session", session_id=item.id),
            "icon": "bi-calendar3",
        })
    return jsonify({"results": results[:10]})


@management_bp.route("/trainers")
@login_required
def trainers():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    query = Trainer.query.filter_by(workspace_id=workspace.id)
    search = request.args.get("q", "").strip()
    if search:
        query = query.filter(db.or_(Trainer.name.ilike(f"%{search}%"), Trainer.email.ilike(f"%{search}%")))
    items = query.order_by(Trainer.created_at.desc()).all()
    return render_template("management/trainers/list.html", workspace=workspace, items=items, search=search)


@management_bp.route("/trainers/create", methods=["GET", "POST"])
@login_required
def trainer_create():
    workspace = active_workspace()
    if not workspace or not can_manage():
        abort(403)
    form = TrainerForm()
    if form.validate_on_submit():
        item = Trainer(workspace_id=workspace.id, name=form.name.data.strip(), email=form.email.data.strip().lower(),
                       phone=form.phone.data, specialization=form.specialization.data,
                       qualifications=form.qualifications.data, experience=form.experience.data, status=form.status.data)
        db.session.add(item)
        db.session.flush()
        log_action(workspace, f"Created trainer {item.name}", "Trainer", item.id)
        db.session.commit()
        flash("Trainer created successfully.", "success")
        return redirect(url_for("management.trainers"))
    return render_template("management/trainers/form.html", form=form, title="Add trainer")


@management_bp.route("/trainers/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def trainer_edit(item_id):
    workspace = active_workspace()
    item = db.session.get(Trainer, item_id)
    if not workspace or not can_manage() or not item or item.workspace_id != workspace.id:
        abort(404)
    form = TrainerForm(obj=item)
    if form.validate_on_submit():
        form.populate_obj(item)
        item.email = item.email.strip().lower()
        log_action(workspace, f"Updated trainer {item.name}", "Trainer", item.id)
        db.session.commit()
        flash("Trainer updated successfully.", "success")
        return redirect(url_for("management.trainers"))
    return render_template("management/trainers/form.html", form=form, title="Edit trainer", item=item)


@management_bp.route("/learners")
@login_required
def learners():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    search = request.args.get("q", "").strip()
    query = Learner.query.filter_by(workspace_id=workspace.id)
    if search:
        query = query.filter(db.or_(Learner.name.ilike(f"%{search}%"), Learner.email.ilike(f"%{search}%")))
    items = query.order_by(Learner.created_at.desc()).all()
    return render_template("management/learners/list.html", workspace=workspace, items=items, search=search)


@management_bp.route("/learners/create", methods=["GET", "POST"])
@login_required
def learner_create():
    workspace = active_workspace()
    if not workspace or not can_manage():
        abort(403)
    form = LearnerForm()
    if form.validate_on_submit():
        item = Learner(workspace_id=workspace.id, name=form.name.data.strip(), email=form.email.data.strip().lower(),
                       phone=form.phone.data, department=form.department.data, status=form.status.data)
        db.session.add(item)
        db.session.flush()
        log_action(workspace, f"Created learner {item.name}", "Learner", item.id)
        db.session.commit()
        flash("Learner created successfully.", "success")
        return redirect(url_for("management.learners"))
    return render_template("management/learners/form.html", form=form, title="Add learner")


@management_bp.route("/learners/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def learner_edit(item_id):
    workspace = active_workspace()
    item = db.session.get(Learner, item_id)
    if not workspace or not can_manage() or not item or item.workspace_id != workspace.id:
        abort(404)
    form = LearnerForm(obj=item)
    if form.validate_on_submit():
        form.populate_obj(item)
        item.email = item.email.strip().lower()
        log_action(workspace, f"Updated learner {item.name}", "Learner", item.id)
        db.session.commit()
        flash("Learner updated successfully.", "success")
        return redirect(url_for("management.learners"))
    return render_template("management/learners/form.html", form=form, title="Edit learner", item=item)


@management_bp.route("/departments")
@login_required
def departments():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    items = Department.query.filter_by(workspace_id=workspace.id).order_by(Department.name).all()
    return render_template("management/departments/list.html", workspace=workspace, items=items)


@management_bp.route("/departments/create", methods=["GET", "POST"])
@login_required
def department_create():
    workspace = active_workspace()
    if not workspace or not can_manage():
        abort(403)
    form = DepartmentForm()
    if form.validate_on_submit():
        item = Department(workspace_id=workspace.id, name=form.name.data.strip(), description=form.description.data)
        db.session.add(item)
        db.session.flush()
        log_action(workspace, f"Created department {item.name}", "Department", item.id)
        db.session.commit()
        flash("Department created successfully.", "success")
        return redirect(url_for("management.departments"))
    return render_template("management/simple_form.html", form=form, title="Add department")


@management_bp.route("/cohorts")
@login_required
def cohorts():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    items = Cohort.query.filter_by(workspace_id=workspace.id).order_by(Cohort.created_at.desc()).all()
    return render_template("management/cohorts/list.html", workspace=workspace, items=items)


@management_bp.route("/cohorts/create", methods=["GET", "POST"])
@login_required
def cohort_create():
    workspace = active_workspace()
    if not workspace or not can_manage():
        abort(403)
    form = CohortForm()
    if form.validate_on_submit():
        item = Cohort(workspace_id=workspace.id, name=form.name.data.strip(),
                      description=form.description.data, status=form.status.data)
        db.session.add(item)
        db.session.flush()
        log_action(workspace, f"Created cohort {item.name}", "Cohort", item.id)
        db.session.commit()
        flash("Cohort created successfully.", "success")
        return redirect(url_for("management.cohorts"))
    return render_template("management/simple_form.html", form=form, title="Add cohort")


@management_bp.route("/programs")
@login_required
def programs():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    search = request.args.get("q", "").strip()
    query = TrainingProgram.query.filter_by(workspace_id=workspace.id)
    if search:
        query = query.filter(TrainingProgram.name.ilike(f"%{search}%"))
    items = query.order_by(TrainingProgram.created_at.desc()).all()
    return render_template("management/programs/list.html", workspace=workspace, items=items, search=search)


@management_bp.route("/programs/create", methods=["GET", "POST"])
@login_required
def program_create():
    workspace = active_workspace()
    if not workspace or not can_manage():
        abort(403)
    form = ProgramForm()
    if form.validate_on_submit():
        item = TrainingProgram(workspace_id=workspace.id, name=form.name.data.strip(),
                               description=form.description.data, start_date=form.start_date.data,
                               end_date=form.end_date.data, duration_hours=form.duration_hours.data,
                               status=form.status.data)
        db.session.add(item)
        db.session.flush()
        log_action(workspace, f"Created program {item.name}", "Program", item.id)
        db.session.commit()
        flash("Program created successfully.", "success")
        return redirect(url_for("management.programs"))
    return render_template("management/programs/form.html", form=form, title="Add program")


@management_bp.route("/programs/<int:item_id>", methods=["GET", "POST"])
@login_required
def program_detail(item_id):
    workspace = active_workspace()
    item = db.session.get(TrainingProgram, item_id)
    if not workspace or not item or item.workspace_id != workspace.id:
        abort(404)

    if request.method == "POST" and can_manage():
        action = request.form.get("action")
        if action == "assign_trainer":
            trainer_id = request.form.get("trainer_id", type=int)
            if trainer_id:
                existing = ProgramTrainer.query.filter_by(program_id=item.id, trainer_id=trainer_id).first()
                if not existing:
                    db.session.add(ProgramTrainer(workspace_id=workspace.id, program_id=item.id, trainer_id=trainer_id))
                    flash("Trainer assigned.", "success")
        elif action == "enroll_learner":
            learner_id = request.form.get("learner_id", type=int)
            cohort_id = request.form.get("cohort_id", type=int) or None
            if learner_id:
                existing = ProgramLearner.query.filter_by(program_id=item.id, learner_id=learner_id).first()
                if not existing:
                    db.session.add(ProgramLearner(
                        workspace_id=workspace.id, program_id=item.id,
                        learner_id=learner_id, cohort_id=cohort_id,
                    ))
                    flash("Learner enrolled.", "success")
        db.session.commit()
        log_action(workspace, f"Updated enrollments for {item.name}", "Program", item.id)
        db.session.commit()
        return redirect(url_for("management.program_detail", item_id=item.id))

    trainer_links = ProgramTrainer.query.filter_by(program_id=item.id).all()
    learner_links = ProgramLearner.query.filter_by(program_id=item.id).all()
    trainers = Trainer.query.filter_by(workspace_id=workspace.id, status="Active").all()
    learners = Learner.query.filter_by(workspace_id=workspace.id, status="Active").all()
    cohorts = Cohort.query.filter_by(workspace_id=workspace.id, status="Active").all()
    return render_template(
        "management/programs/detail.html", workspace=workspace, item=item,
        trainer_links=trainer_links, learner_links=learner_links,
        trainers=trainers, learners=learners, cohorts=cohorts,
    )


@management_bp.route("/programs/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def program_edit(item_id):
    workspace = active_workspace()
    item = db.session.get(TrainingProgram, item_id)
    if not workspace or not can_manage() or not item or item.workspace_id != workspace.id:
        abort(404)
    form = ProgramForm(obj=item)
    if form.validate_on_submit():
        form.populate_obj(item)
        log_action(workspace, f"Updated program {item.name}", "Program", item.id)
        db.session.commit()
        flash("Program updated successfully.", "success")
        return redirect(url_for("management.program_detail", item_id=item.id))
    return render_template("management/programs/form.html", form=form, title="Edit program", item=item)


@management_bp.route("/schedule")
@login_required
def schedule():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    items = TrainingSession.query.filter_by(workspace_id=workspace.id).order_by(
        TrainingSession.session_date.desc(), TrainingSession.start_time.desc()
    ).all()
    programs = TrainingProgram.query.filter_by(workspace_id=workspace.id).all()
    trainers = Trainer.query.filter_by(workspace_id=workspace.id, status="Active").all()
    return render_template("management/schedule/list.html", workspace=workspace, items=items,
                           programs=programs, trainers=trainers)


@management_bp.route("/schedule/create", methods=["GET", "POST"])
@login_required
def session_create():
    workspace = active_workspace()
    if not workspace or not can_manage():
        abort(403)
    form = SessionForm()
    form.program_id.choices = [(p.id, p.name) for p in TrainingProgram.query.filter_by(workspace_id=workspace.id).all()]
    form.trainer_id.choices = [(-1, "No trainer assigned")] + [
        (t.id, t.name) for t in Trainer.query.filter_by(workspace_id=workspace.id, status="Active").all()
    ]
    if form.validate_on_submit():
        if form.end_time.data <= form.start_time.data:
            flash("End time must be later than start time.", "danger")
        else:
            trainer_id = None if form.trainer_id.data == -1 else form.trainer_id.data
            conflict = None
            if trainer_id:
                conflict = TrainingSession.query.filter(
                    TrainingSession.workspace_id == workspace.id,
                    TrainingSession.trainer_id == trainer_id,
                    TrainingSession.session_date == form.session_date.data,
                    TrainingSession.start_time < form.end_time.data,
                    TrainingSession.end_time > form.start_time.data,
                ).first()
            if conflict:
                flash(f"Scheduling conflict: {conflict.title} overlaps this time.", "danger")
            else:
                item = TrainingSession(
                    workspace_id=workspace.id, program_id=form.program_id.data,
                    trainer_id=trainer_id,
                    title=form.title.data.strip(), session_date=form.session_date.data,
                    start_time=form.start_time.data, end_time=form.end_time.data,
                    location=form.location.data, meeting_link=form.meeting_link.data, status=form.status.data,
                )
                db.session.add(item)
                db.session.flush()
                log_action(workspace, f"Created session {item.title}", "Session", item.id)
                db.session.commit()
                flash("Training session scheduled.", "success")
                return redirect(url_for("management.schedule"))
    return render_template("management/schedule/form.html", form=form, title="Schedule session")


@management_bp.route("/attendance")
@login_required
def attendance():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    sessions = TrainingSession.query.filter_by(workspace_id=workspace.id).order_by(
        TrainingSession.session_date.desc()
    ).all()
    records = Attendance.query.filter_by(workspace_id=workspace.id).all()
    return render_template("management/attendance/list.html", workspace=workspace,
                           sessions=sessions, records=records)


@management_bp.route("/attendance/<int:session_id>", methods=["GET", "POST"])
@login_required
def attendance_session(session_id):
    workspace = active_workspace()
    item = db.session.get(TrainingSession, session_id)
    if not workspace or not item or item.workspace_id != workspace.id:
        abort(404)
    learners = Learner.query.filter_by(workspace_id=workspace.id, status="Active").order_by(Learner.name).all()
    existing = {a.learner_id: a for a in Attendance.query.filter_by(session_id=session_id).all()}
    if request.method == "POST":
        if not can_manage():
            abort(403)
        for learner in learners:
            status = request.form.get(f"status_{learner.id}", "Absent")
            remarks = request.form.get(f"remarks_{learner.id}", "").strip()
            record = existing.get(learner.id)
            if record:
                record.status = status
                record.remarks = remarks
            else:
                db.session.add(Attendance(
                    workspace_id=workspace.id, session_id=session_id,
                    learner_id=learner.id, status=status, remarks=remarks,
                ))
        log_action(workspace, f"Updated attendance for {item.title}", "Session", item.id)
        db.session.commit()
        flash("Attendance saved successfully.", "success")
        return redirect(url_for("management.attendance"))
    return render_template("management/attendance/session.html", workspace=workspace, item=item,
                           learners=learners, existing=existing)


@management_bp.route("/evaluations")
@login_required
def evaluations():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    items = PerformanceEvaluation.query.filter_by(workspace_id=workspace.id).order_by(
        PerformanceEvaluation.created_at.desc()
    ).all()
    return render_template("management/evaluations/list.html", workspace=workspace, items=items)


@management_bp.route("/evaluations/create", methods=["GET", "POST"])
@login_required
def evaluation_create():
    workspace = active_workspace()
    if not workspace or not can_manage():
        abort(403)
    form = EvaluationForm()
    form.program_id.choices = [(p.id, p.name) for p in TrainingProgram.query.filter_by(workspace_id=workspace.id).all()]
    form.learner_id.choices = [(l.id, l.name) for l in Learner.query.filter_by(workspace_id=workspace.id, status="Active").all()]
    form.trainer_id.choices = [(-1, "No trainer")] + [
        (t.id, t.name) for t in Trainer.query.filter_by(workspace_id=workspace.id, status="Active").all()
    ]
    if form.validate_on_submit():
        if form.score.data > form.max_score.data:
            flash("Score cannot exceed the maximum score.", "danger")
        else:
            item = PerformanceEvaluation(
                workspace_id=workspace.id, program_id=form.program_id.data,
                learner_id=form.learner_id.data,
                trainer_id=None if form.trainer_id.data == -1 else form.trainer_id.data,
                score=form.score.data, max_score=form.max_score.data, feedback=form.feedback.data,
            )
            db.session.add(item)
            db.session.flush()
            log_action(workspace, "Created performance evaluation", "Evaluation", item.id)
            db.session.commit()
            flash("Evaluation saved successfully.", "success")
            return redirect(url_for("management.evaluations"))
    return render_template("management/evaluations/form.html", form=form, title="Add evaluation")


@management_bp.route("/resources")
@login_required
def resources():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    items = LearningResource.query.filter_by(workspace_id=workspace.id).order_by(
        LearningResource.created_at.desc()
    ).all()
    return render_template("management/resources/list.html", workspace=workspace, items=items)


@management_bp.route("/resources/create", methods=["GET", "POST"])
@login_required
def resource_create():
    workspace = active_workspace()
    if not workspace or not can_manage():
        abort(403)
    form = ResourceForm()
    form.program_id.choices = [(p.id, p.name) for p in TrainingProgram.query.filter_by(workspace_id=workspace.id).all()]
    if form.validate_on_submit():
        upload = form.upload.data
        original_name = None
        stored_name = None
        if upload and upload.filename:
            original_name = secure_filename(upload.filename)
            extension = original_name.rsplit(".", 1)[1].lower() if "." in original_name else ""
            if extension not in current_app.config["ALLOWED_RESOURCE_EXTENSIONS"]:
                flash("That file type is not allowed.", "danger")
                return render_template("management/resources/form.html", form=form, title="Add resource")
            workspace_folder = os.path.join(current_app.config["UPLOAD_FOLDER"], str(workspace.id))
            os.makedirs(workspace_folder, exist_ok=True)
            stored_name = f"{uuid.uuid4().hex}_{original_name}"
            upload.save(os.path.join(workspace_folder, stored_name))
        item = LearningResource(
            workspace_id=workspace.id, program_id=form.program_id.data, title=form.title.data.strip(),
            url=form.url.data, file_name=original_name, stored_name=stored_name,
            description=form.description.data,
        )
        db.session.add(item)
        db.session.flush()
        log_action(workspace, f"Added resource {item.title}", "Resource", item.id)
        db.session.commit()
        flash("Learning resource added.", "success")
        return redirect(url_for("management.resources"))
    return render_template("management/resources/form.html", form=form, title="Add resource")


@management_bp.route("/resources/<int:item_id>/download")
@login_required
def resource_download(item_id):
    workspace = active_workspace()
    item = db.session.get(LearningResource, item_id)
    if not workspace or not item or item.workspace_id != workspace.id or not item.stored_name:
        abort(404)
    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], str(workspace.id))
    return send_from_directory(folder, item.stored_name, as_attachment=True, download_name=item.file_name)


@management_bp.route("/reports")
@login_required
def reports():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    trainers = Trainer.query.filter_by(workspace_id=workspace.id).count()
    learners = Learner.query.filter_by(workspace_id=workspace.id).count()
    programs = TrainingProgram.query.filter_by(workspace_id=workspace.id).count()
    sessions = TrainingSession.query.filter_by(workspace_id=workspace.id).count()
    attendance_records = Attendance.query.filter_by(workspace_id=workspace.id).all()
    present = sum(1 for record in attendance_records if record.status in ("Present", "Late"))
    attendance_rate = round(present / len(attendance_records) * 100) if attendance_records else 0
    evaluations = PerformanceEvaluation.query.filter_by(workspace_id=workspace.id).all()
    average_score = round(sum(e.score / e.max_score * 100 for e in evaluations) / len(evaluations), 1) if evaluations else 0
    return render_template("management/reports/dashboard.html", workspace=workspace,
                           trainers=trainers, learners=learners, programs=programs, sessions=sessions,
                           attendance_rate=attendance_rate, average_score=average_score)


@management_bp.route("/reports/export.csv")
@login_required
def export_csv():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Category", "Name", "Status", "Email"])
    for trainer in Trainer.query.filter_by(workspace_id=workspace.id).all():
        writer.writerow(["Trainer", trainer.name, trainer.status, trainer.email])
    for learner in Learner.query.filter_by(workspace_id=workspace.id).all():
        writer.writerow(["Learner", learner.name, learner.status, learner.email])
    for program in TrainingProgram.query.filter_by(workspace_id=workspace.id).all():
        writer.writerow(["Program", program.name, program.status, ""])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={workspace.slug}-report.csv"},
    )


@management_bp.route("/reports/export.pdf")
@login_required
def export_pdf():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    width, height = A4
    pdf.setTitle(f"{workspace.name} report")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, height - 60, f"{workspace.name} - Analytics Report")
    pdf.setFont("Helvetica", 11)
    y = height - 100
    stats = [
        ("Trainers", Trainer.query.filter_by(workspace_id=workspace.id).count()),
        ("Learners", Learner.query.filter_by(workspace_id=workspace.id).count()),
        ("Programs", TrainingProgram.query.filter_by(workspace_id=workspace.id).count()),
        ("Sessions", TrainingSession.query.filter_by(workspace_id=workspace.id).count()),
    ]
    for label, value in stats:
        pdf.drawString(50, y, f"{label}: {value}")
        y -= 24
    pdf.showPage()
    pdf.save()
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={workspace.slug}-report.pdf"},
    )


@management_bp.route("/notifications")
@login_required
def notifications():
    workspace = active_workspace()
    if not workspace:
        return redirect(url_for("workspace.index"))
    items = Notification.query.filter_by(workspace_id=workspace.id, user_id=current_user.id).order_by(
        Notification.created_at.desc()
    ).all()
    return render_template("management/notifications.html", workspace=workspace, items=items)


@management_bp.route("/notifications/<int:item_id>/read", methods=["POST"])
@login_required
def notification_read(item_id):
    workspace = active_workspace()
    item = db.session.get(Notification, item_id)
    if not workspace or not item or item.workspace_id != workspace.id or item.user_id != current_user.id:
        abort(404)
    item.is_read = True
    db.session.commit()
    return redirect(item.link or url_for("management.notifications"))
