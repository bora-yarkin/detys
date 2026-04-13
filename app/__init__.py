# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

from pathlib import Path
from urllib.parse import urlparse, urljoin

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, request, url_for, flash  # Flask'ı içe aktar

# Load envs before importing config so DATABASE_URL/SECRET_KEY are available
base_path = Path(__file__).resolve().parent
load_dotenv(base_path.parent / ".env")
load_dotenv(base_path.parent / "instance" / ".env")

from app.core.config import Config  # noqa: E402
from app.core.extensions import db, login_manager, migrate, mail, csrf  # noqa: E402
from app.routes import register_routes  # noqa: E402
from app.core.scheduler import scheduler  # noqa: E402
from flask_wtf.csrf import generate_csrf  # noqa: E402
from app.core.assets import ensure_frontend_assets  # noqa: E402
from app.core.security import sanitize_markup, plain_preview  # noqa: E402
from flask_wtf.csrf import CSRFError  # noqa: E402


def create_app():
    app = Flask(__name__)  # Flask uygulamasını oluştur
    app.config.from_object(Config)  # Konfigürasyonu çağır

    # Flask genişletmelerini başlat
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)
    csrf.init_app(app)

    if app.config.get("ENABLE_SCHEDULER", True):
        scheduler.init_app(app)
        scheduler.start()

    # Flask-Login yapılandırması
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    def _is_safe_url(target: str) -> bool:
        """Prevent open redirects when preserving the originally requested path."""
        if not target:
            return False
        ref_url = urlparse(request.host_url)
        test_url = urlparse(urljoin(request.host_url, target))
        return (
            test_url.scheme in ("http", "https")
            and ref_url.netloc == test_url.netloc
            and test_url.path.startswith("/")
        )

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        next_url = request.url
        safe_next = next_url if _is_safe_url(next_url) else None
        accept_header = request.headers.get("Accept", "")
        wants_json = request.headers.get("X-Requested-With") == "XMLHttpRequest" or (
            "application/json" in accept_header and "text/html" not in accept_header
        )

        if wants_json:
            response = jsonify({"status": "unauthorized", "message": "Login required", "next": safe_next})
            response.status_code = 401
            response.headers["X-Auth-Required"] = "1"
            return response

        modal_target = url_for("main.index", auth="login")
        if safe_next:
            modal_target = url_for("main.index", auth="login", next=safe_next)
        return redirect(modal_target)

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        message = e.description or "CSRF validation failed. Please refresh and try again."
        wants_json = request.headers.get("X-Requested-With") == "XMLHttpRequest" or (
            "application/json" in request.headers.get("Accept", "") and "text/html" not in request.headers.get("Accept", "")
        )
        if wants_json:
            return jsonify({"status": "error", "message": message}), 400
        flash(message, "danger")
        modal_target = url_for("main.index", auth="login")
        next_param = request.args.get("next") or request.form.get("next")
        if next_param and _is_safe_url(next_param):
            modal_target = url_for("main.index", auth="login", next=next_param)
        return redirect(modal_target)

    @app.context_processor
    def inject_csrf_token():
        return dict(csrf_token=generate_csrf)  # CSRF token'ını ekle

    # Sanitize untrusted HTML before rendering
    app.jinja_env.filters["sanitize_html"] = lambda value: sanitize_markup(value)
    app.jinja_env.filters["plain_preview"] = lambda value: plain_preview(value)

    register_routes(app)  # Rotaları kaydet

    # Download/update frontend assets on startup so fonts/icons stay local and fresh
    refresh_assets = app.config.get("REFRESH_FRONTEND_ASSETS_ON_STARTUP", True)
    ensure_frontend_assets(app, force=refresh_assets)

    return app
