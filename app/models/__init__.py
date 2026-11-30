from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, index=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    platform_role = db.Column(db.String(30), nullable=False, default="User")
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    memberships = db.relationship("WorkspaceMember", back_populates="user", cascade="all, delete-orphan")
    owned_workspaces = db.relationship("Workspace", back_populates="owner")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Workspace(TimestampMixin, db.Model):
    __tablename__ = "workspaces"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    workspace_type = db.Column(db.String(50), nullable=False)
    slug = db.Column(db.String(160), unique=True, index=True, nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    owner = db.relationship("User", back_populates="owned_workspaces")
    members = db.relationship("WorkspaceMember", back_populates="workspace", cascade="all, delete-orphan")


class WorkspaceMember(TimestampMixin, db.Model):
    __tablename__ = "workspace_members"

    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    role = db.Column(db.String(30), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    workspace = db.relationship("Workspace", back_populates="members")
    user = db.relationship("User", back_populates="memberships")

    __table_args__ = (
        db.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),
    )


class Trainer(TimestampMixin, db.Model):
    __tablename__ = "trainers"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(30))
    specialization = db.Column(db.String(120))
    qualifications = db.Column(db.String(255))
    experience = db.Column(db.String(120))
    status = db.Column(db.String(20), nullable=False, default="Active")
    workspace = db.relationship("Workspace")


class Learner(TimestampMixin, db.Model):
    __tablename__ = "learners"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(30))
    department = db.Column(db.String(120))
    status = db.Column(db.String(20), nullable=False, default="Active")
    workspace = db.relationship("Workspace")


class Department(TimestampMixin, db.Model):
    __tablename__ = "departments"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text)


class Cohort(TimestampMixin, db.Model):
    __tablename__ = "cohorts"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), nullable=False, default="Active")


class TrainingProgram(TimestampMixin, db.Model):
    __tablename__ = "training_programs"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    duration_hours = db.Column(db.Integer)
    status = db.Column(db.String(20), nullable=False, default="Upcoming")


class ProgramTrainer(TimestampMixin, db.Model):
    __tablename__ = "program_trainers"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id"), nullable=False)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainers.id"), nullable=False)
    trainer = db.relationship("Trainer")
    __table_args__ = (db.UniqueConstraint("program_id", "trainer_id", name="uq_program_trainer"),)


class ProgramLearner(TimestampMixin, db.Model):
    __tablename__ = "program_learners"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id"), nullable=False)
    learner_id = db.Column(db.Integer, db.ForeignKey("learners.id"), nullable=False)
    cohort_id = db.Column(db.Integer, db.ForeignKey("cohorts.id"))
    learner = db.relationship("Learner")
    cohort = db.relationship("Cohort")
    __table_args__ = (db.UniqueConstraint("program_id", "learner_id", name="uq_program_learner"),)


class TrainingSession(TimestampMixin, db.Model):
    __tablename__ = "training_sessions"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id"), nullable=False)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainers.id"))
    title = db.Column(db.String(150), nullable=False)
    session_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    location = db.Column(db.String(255))
    meeting_link = db.Column(db.String(255))
    status = db.Column(db.String(20), nullable=False, default="Scheduled")
    program = db.relationship("TrainingProgram")
    trainer = db.relationship("Trainer")


class Attendance(TimestampMixin, db.Model):
    __tablename__ = "attendance"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    session_id = db.Column(db.Integer, db.ForeignKey("training_sessions.id"), nullable=False)
    learner_id = db.Column(db.Integer, db.ForeignKey("learners.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Present")
    remarks = db.Column(db.String(255))
    __table_args__ = (db.UniqueConstraint("session_id", "learner_id", name="uq_session_learner_attendance"),)


class PerformanceEvaluation(TimestampMixin, db.Model):
    __tablename__ = "performance_evaluations"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id"), nullable=False)
    learner_id = db.Column(db.Integer, db.ForeignKey("learners.id"), nullable=False)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainers.id"))
    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, nullable=False, default=100)
    feedback = db.Column(db.Text)


class LearningResource(TimestampMixin, db.Model):
    __tablename__ = "learning_resources"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    url = db.Column(db.String(500))
    file_name = db.Column(db.String(255))
    stored_name = db.Column(db.String(255))
    description = db.Column(db.Text)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    link = db.Column(db.String(255))
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspaces.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(255), nullable=False)
    entity_type = db.Column(db.String(50))
    entity_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
