"""Flask Application Factory for CyberShield."""

import click
from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from config import Config, validate_production_config
from app.extensions import db, limiter, migrate
from app.routes.api import api_bp
from app.content.seed import seed_demo_statistics, seed_educational_content
from app.models import QuizResults, ScanStatistics


def create_app(config_class: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Enforce strict production guardrails (no-op in dev & tests)
    for warn_msg in validate_production_config(app.config):
        app.logger.warning(warn_msg)

    # Extensions
    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config.get("ALLOWED_ORIGINS", ["*"])}},
        supports_credentials=True,
    )

    # Register blueprints
    app.register_blueprint(api_bp)

    # Security response headers
    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cache-Control"] = "no-store"
        return response

    # Consistent JSON error handling (never leak stack traces in production)
    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err):
        max_mb = app.config.get("MAX_CONTENT_LENGTH", 10 * 1024 * 1024) // (1024 * 1024)
        return jsonify({
            "error": f"Uploaded file is too large. Maximum allowed size is {max_mb} MB."
        }), 413

    @app.errorhandler(429)
    def handle_rate_limit(_err):
        return jsonify({
            "error": "Too many requests. Please wait a moment and try again."
        }), 429

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        return jsonify({"error": err.description or "Request error."}), err.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(_err):
        return jsonify({
            "error": "An unexpected server error occurred. Please try again."
        }), 500

    # Root info endpoint
    @app.route("/", methods=["GET"])
    def root():
        return jsonify({
            "name": "CyberShield Backend API",
            "status": "running",
            "health_endpoint": "/api/health",
        }), 200

    # CLI commands for DB setup & dev-only demo seeding
    @app.cli.command("init-db")
    def cli_init_db():
        """Create tables and seed educational articles, quiz questions, and scenarios."""
        db.create_all()
        summary = seed_educational_content()
        click.echo(f"Database initialized. Seeded: {summary}")

    @app.cli.command("seed-demo")
    def cli_seed_demo():
        """Seed clearly labeled development-only demonstration statistics (is_demo=True)."""
        db.create_all()
        summary = seed_demo_statistics()
        click.echo(f"Demo data result: {summary}")

    @app.cli.command("clear-demo")
    def cli_clear_demo():
        """Remove all demonstration statistics (is_demo=True)."""
        s_del = ScanStatistics.query.filter_by(is_demo=True).delete()
        q_del = QuizResults.query.filter_by(is_demo=True).delete()
        db.session.commit()
        click.echo(f"Removed {s_del} demo scan rows and {q_del} demo quiz rows.")

    # Auto-create schema and seed educational content (never seeds demo stats!)
    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING"):
            seed_educational_content()

    return app
