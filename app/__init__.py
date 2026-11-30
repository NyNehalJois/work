from flask import Flask, render_template

from config import Config
from app.extensions import db, login_manager, migrate


def create_app(config_object=None):
    app = Flask(__name__)
    app.config.from_object(config_object or Config)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from app.routes.auth import auth_bp
    from app.routes.workspace import workspace_bp
    from app.routes.management import management_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(workspace_bp)
    app.register_blueprint(management_bp)

    @app.context_processor
    def inject_globals():
        from flask import session
        from app.models import Workspace
        active_id = session.get("active_workspace_id")
        active_workspace = db.session.get(Workspace, active_id) if active_id else None
        return {"active_workspace": active_workspace}

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template("errors/500.html"), 500

    return app
