import os
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config.database import init_db, db
from config.settings import (
    SECRET_KEY, DEBUG, CORS_ORIGINS, CORS_ALLOW_CREDENTIALS,
    LOG_LEVEL, LOG_FILE, RATE_LIMIT_DEFAULT, UPLOAD_FOLDER,
    MAX_CONTENT_LENGTH, REDIS_URL, DATABASE_URI, FEATURE_FLAGS,
)


def create_app(config_override=None):
    app = Flask(__name__, template_folder="templates")

    app.config["SECRET_KEY"] = SECRET_KEY
    app.config["DEBUG"] = DEBUG
    app.config["DATABASE_URI"] = DATABASE_URI
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

    if config_override:
        app.config.update(config_override)

    CORS(app, origins=CORS_ORIGINS, supports_credentials=CORS_ALLOW_CREDENTIALS)

    init_db(app)

    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=[RATE_LIMIT_DEFAULT],
        storage_uri=REDIS_URL,
    )

    setup_logging(app)

    from src.auth.routes import auth_bp
    from src.api.assets import assets_bp
    from src.api.tickets import tickets_bp
    from src.api.users import users_bp
    from src.api.reports import reports_bp
    from src.api.integrations import integrations_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(assets_bp, url_prefix="/api/assets")
    app.register_blueprint(tickets_bp, url_prefix="/api/tickets")
    app.register_blueprint(users_bp, url_prefix="/api/users")
    app.register_blueprint(reports_bp, url_prefix="/api/reports")
    app.register_blueprint(integrations_bp, url_prefix="/api/integrations")

    if FEATURE_FLAGS.get("enable_api_v2"):
        from src.api.v2 import api_v2_bp
        app.register_blueprint(api_v2_bp, url_prefix="/api/v2")

    @app.route("/health")
    def health_check():
        return {"status": "ok", "version": "2.4.1"}

    @app.errorhandler(404)
    def not_found(e):
        return {"error": "resource not found"}, 404

    @app.errorhandler(500)
    def internal_error(e):
        app.logger.error("Internal error: %s", str(e))
        return {"error": "internal server error", "detail": str(e)}, 500

    return app


def setup_logging(app):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    handler = RotatingFileHandler(LOG_FILE, maxBytes=10485760, backupCount=5)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    handler.setFormatter(formatter)
    handler.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))
    app.logger.addHandler(handler)
    app.logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=DEBUG)
