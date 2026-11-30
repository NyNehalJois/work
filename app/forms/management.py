from flask_wtf import FlaskForm
from wtforms import DateField, FloatField, IntegerField, SelectField, StringField, TextAreaField, TimeField, SubmitField
from flask_wtf.file import FileField, FileAllowed
from wtforms.validators import DataRequired, Email, Length, Optional, NumberRange


class TrainerForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=255)])
    phone = StringField("Phone", validators=[Optional(), Length(max=30)])
    specialization = StringField("Specialization", validators=[Optional(), Length(max=120)])
    qualifications = StringField("Qualifications", validators=[Optional(), Length(max=255)])
    experience = StringField("Experience", validators=[Optional(), Length(max=120)])
    status = SelectField("Status", choices=[("Active", "Active"), ("Inactive", "Inactive")])
    submit = SubmitField("Save trainer")


class LearnerForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=255)])
    phone = StringField("Phone", validators=[Optional(), Length(max=30)])
    department = StringField("Department", validators=[Optional(), Length(max=120)])
    status = SelectField("Status", choices=[("Active", "Active"), ("Inactive", "Inactive")])
    submit = SubmitField("Save learner")


class DepartmentForm(FlaskForm):
    name = StringField("Department name", validators=[DataRequired(), Length(max=120)])
    description = TextAreaField("Description", validators=[Optional()])
    submit = SubmitField("Save department")


class CohortForm(FlaskForm):
    name = StringField("Cohort name", validators=[DataRequired(), Length(max=120)])
    description = TextAreaField("Description", validators=[Optional()])
    status = SelectField("Status", choices=[("Active", "Active"), ("Inactive", "Inactive")])
    submit = SubmitField("Save cohort")


class ProgramForm(FlaskForm):
    name = StringField("Program name", validators=[DataRequired(), Length(max=150)])
    description = TextAreaField("Description", validators=[Optional()])
    start_date = DateField("Start date", validators=[Optional()])
    end_date = DateField("End date", validators=[Optional()])
    duration_hours = IntegerField("Duration (hours)", validators=[Optional(), NumberRange(min=1)])
    status = SelectField("Status", choices=[
        ("Upcoming", "Upcoming"), ("Ongoing", "Ongoing"),
        ("Completed", "Completed"), ("Cancelled", "Cancelled"),
    ])
    submit = SubmitField("Save program")


class SessionForm(FlaskForm):
    title = StringField("Session title", validators=[DataRequired(), Length(max=150)])
    program_id = SelectField("Program", coerce=int, validators=[DataRequired()])
    trainer_id = SelectField("Trainer", coerce=int, validators=[Optional()])
    session_date = DateField("Date", validators=[DataRequired()])
    start_time = TimeField("Start time", validators=[DataRequired()])
    end_time = TimeField("End time", validators=[DataRequired()])
    location = StringField("Location", validators=[Optional(), Length(max=255)])
    meeting_link = StringField("Meeting link", validators=[Optional(), Length(max=255)])
    status = SelectField("Status", choices=[
        ("Scheduled", "Scheduled"), ("Completed", "Completed"), ("Cancelled", "Cancelled")
    ])
    submit = SubmitField("Save session")


class EvaluationForm(FlaskForm):
    program_id = SelectField("Program", coerce=int, validators=[DataRequired()])
    learner_id = SelectField("Learner", coerce=int, validators=[DataRequired()])
    trainer_id = SelectField("Trainer", coerce=int, validators=[Optional()])
    score = FloatField("Score", validators=[DataRequired(), NumberRange(min=0)])
    max_score = FloatField("Maximum score", validators=[DataRequired(), NumberRange(min=1)])
    feedback = TextAreaField("Feedback", validators=[Optional()])
    submit = SubmitField("Save evaluation")


class ResourceForm(FlaskForm):
    title = StringField("Resource title", validators=[DataRequired(), Length(max=150)])
    program_id = SelectField("Program", coerce=int, validators=[DataRequired()])
    url = StringField("External URL", validators=[Optional(), Length(max=500)])
    upload = FileField("Upload file")
    description = TextAreaField("Description", validators=[Optional()])
    submit = SubmitField("Save resource")
