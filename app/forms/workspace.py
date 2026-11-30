from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length


WORKSPACE_TYPES = [
    ("training_institute", "Training Institute"),
    ("corporate", "Corporate Organization"),
    ("independent_trainer", "Independent Trainer"),
    ("educational", "Educational Institution"),
]


class WorkspaceForm(FlaskForm):
    name = StringField("Workspace name", validators=[DataRequired(), Length(min=2, max=150)])
    workspace_type = SelectField(
        "Workspace type",
        choices=WORKSPACE_TYPES,
        validators=[DataRequired()],
    )
    submit = SubmitField("Create workspace")
