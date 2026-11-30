# Trainova — Trainer Management Platform

A Flask application for training organizations to manage workspaces, members, trainers, learners, programs, sessions, attendance, evaluations, resources, and reports.

## Features

- Account registration, login, profile and password management.
- Multiple workspaces with membership roles and workspace isolation.
- Trainer, learner, department and cohort records.
- Training programs with trainer assignment and learner enrollment.
- Session scheduling with trainer conflict checks.
- Attendance records, performance evaluations and resources.
- Dashboard analytics, notifications, CSV export and PDF export.
- Responsive Bootstrap interface with server-rendered Jinja templates.

## Requirements

- Python 3.10+
- SQLite (included with Python)

No Node.js or frontend build tooling is used.

## Local setup

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
$env:FLASK_APP="run.py"
flask db upgrade
python run.py
```

Open `http://127.0.0.1:5000` and create an account. Create a workspace to begin.

Change `SECRET_KEY` in `.env` before exposing the app beyond local development.

## Tests

```powershell
python -m pytest -q
```

## Database migrations

Create a migration after model changes:

```powershell
$env:FLASK_APP="run.py"
flask db migrate -m "Describe schema change"
flask db upgrade
```

## Prototype limitations

- Workspace members created by an admin without an existing account receive the initial temporary password `Welcome123!`; ask them to change it after signing in.
- Resource upload types and size are configured in `config.py`; files are stored locally under `app/static/uploads/` and are excluded from Git.
- Workspace roles and platform support roles are intentionally predefined.
- For production deployment, configure a strong secret key, HTTPS, secure cookie options, persistent protected upload storage, and a production WSGI server.
