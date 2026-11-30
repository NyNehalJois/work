import re
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.forms.workspace import WorkspaceForm
from app.models import (
    ActivityLog, Attendance, Learner, Trainer, TrainingProgram,
    TrainingSession, User, Workspace, WorkspaceMember,
)


workspace_bp = Blueprint("workspace", __name__)


def unique_slug(name):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    slug = base
    counter = 2
    while Workspace.query.filter_by(slug=slug).first():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


@workspace_bp.route("/")
@login_required
def index():
    memberships = (
        WorkspaceMember.query.filter_by(user_id=current_user.id, is_active=True).all()
    )
    active_id = session.get("active_workspace_id")
    active_workspace = db.session.get(Workspace, active_id) if active_id else None

    if active_workspace and any(
        membership.workspace_id == active_workspace.id for membership in memberships
    ):
        membership = next(
            membership
            for membership in memberships
            if membership.workspace_id == active_workspace.id
        )
        return render_template(
            "workspace/dashboard.html",
            workspace=active_workspace,
            membership=membership,
            trainer_count=Trainer.query.filter_by(workspace_id=active_workspace.id).count(),
            learner_count=Learner.query.filter_by(workspace_id=active_workspace.id).count(),
            program_count=TrainingProgram.query.filter(
                TrainingProgram.workspace_id == active_workspace.id,
                TrainingProgram.status.in_(("Upcoming", "Ongoing")),
            ).count(),
            session_count=TrainingSession.query.filter(
                TrainingSession.workspace_id == active_workspace.id,
                TrainingSession.session_date >= date.today(),
                TrainingSession.status == "Scheduled",
            ).count(),
            upcoming_sessions=TrainingSession.query.filter(
                TrainingSession.workspace_id == active_workspace.id,
                TrainingSession.session_date >= date.today(),
                TrainingSession.status == "Scheduled",
            ).order_by(TrainingSession.session_date, TrainingSession.start_time).limit(5).all(),
            recent_activity=ActivityLog.query.filter_by(
                workspace_id=active_workspace.id
            ).order_by(ActivityLog.created_at.desc()).limit(5).all(),
            attendance_count=Attendance.query.filter_by(
                workspace_id=active_workspace.id
            ).count(),
            present_count=Attendance.query.filter(
                Attendance.workspace_id == active_workspace.id,
                Attendance.status.in_(("Present", "Late")),
            ).count(),
        )

    return render_template("workspace/list.html", memberships=memberships)


@workspace_bp.route("/workspaces/create", methods=["GET", "POST"])
@login_required
def create():
    form = WorkspaceForm()
    if form.validate_on_submit():
        workspace = Workspace(
            name=form.name.data.strip(),
            workspace_type=form.workspace_type.data,
            slug=unique_slug(form.name.data),
            owner_id=current_user.id,
        )
        db.session.add(workspace)
        db.session.flush()
        db.session.add(
            WorkspaceMember(
                workspace_id=workspace.id,
                user_id=current_user.id,
                role="Owner",
            )
        )
        db.session.commit()
        session["active_workspace_id"] = workspace.id
        flash("Workspace created successfully.", "success")
        return redirect(url_for("workspace.index"))

    return render_template("workspace/create.html", form=form)


@workspace_bp.route("/workspaces/<int:workspace_id>/switch")
@login_required
def switch(workspace_id):
    membership = WorkspaceMember.query.filter_by(
        workspace_id=workspace_id,
        user_id=current_user.id,
        is_active=True,
    ).first()
    if not membership:
        flash("You do not have access to that workspace.", "danger")
        return redirect(url_for("workspace.index"))

    session["active_workspace_id"] = workspace_id
    flash("Workspace switched.", "success")
    return redirect(url_for("workspace.index"))


@workspace_bp.route("/workspaces/settings", methods=["GET", "POST"])
@login_required
def settings():
    active_id = session.get("active_workspace_id")
    workspace = db.session.get(Workspace, active_id) if active_id else None
    membership = WorkspaceMember.query.filter_by(
        workspace_id=workspace.id if workspace else -1,
        user_id=current_user.id,
        is_active=True,
    ).first()
    if not workspace or not membership or membership.role not in ("Owner", "Admin"):
        flash("Only workspace owners or admins can change settings.", "danger")
        return redirect(url_for("workspace.index"))
    if request.method == "POST":
        workspace.name = request.form.get("name", "").strip() or workspace.name
        workspace.workspace_type = request.form.get("workspace_type", workspace.workspace_type)
        db.session.commit()
        flash("Workspace settings saved.", "success")
        return redirect(url_for("workspace.index"))
    return render_template("workspace/settings.html", workspace=workspace)


@workspace_bp.route("/workspaces/members", methods=["GET", "POST"])
@login_required
def members():
    active_id = session.get("active_workspace_id")
    workspace = db.session.get(Workspace, active_id) if active_id else None
    membership = WorkspaceMember.query.filter_by(
        workspace_id=workspace.id if workspace else -1,
        user_id=current_user.id,
        is_active=True,
    ).first()
    if not workspace or not membership or membership.role not in ("Owner", "Admin"):
        flash("Only workspace owners or admins can manage members.", "danger")
        return redirect(url_for("workspace.index"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        full_name = request.form.get("full_name", "").strip()
        role = request.form.get("role", "Viewer")
        if role not in ("Owner", "Admin", "Manager", "Trainer", "Learner", "Viewer"):
            role = "Viewer"
        user = User.query.filter_by(email=email).first()
        if not user:
            if not full_name:
                flash("Enter a name for the new member.", "danger")
            else:
                user = User(full_name=full_name, email=email, platform_role="User")
                user.set_password("Welcome123!")
                db.session.add(user)
                db.session.flush()
                db.session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=role))
                db.session.commit()
                flash("Member invited with temporary password Welcome123!", "success")
        else:
            existing = WorkspaceMember.query.filter_by(workspace_id=workspace.id, user_id=user.id).first()
            if existing:
                existing.role = role
                existing.is_active = True
                db.session.commit()
                flash("Member role updated.", "success")
            else:
                db.session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=role))
                db.session.commit()
                flash("Member added to the workspace.", "success")
        return redirect(url_for("workspace.members"))
    members = WorkspaceMember.query.filter_by(workspace_id=workspace.id).all()
    return render_template("workspace/members.html", workspace=workspace, members=members)
