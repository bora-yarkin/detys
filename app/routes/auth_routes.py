# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

from urllib.parse import urlparse, urljoin
from flask import Blueprint, redirect, url_for, flash, request, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import func, or_
from app.models import User
from app.forms import RegistrationForm, LoginForm
from app.core.extensions import db
from app.core.audit import log_audit_event

auth_bp = Blueprint("auth", __name__)


def _is_safe_redirect(target: str) -> bool:
    """
    Only allow relative redirects or ones pointing back to this host.
    Prevents open redirect after login.
    """
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return (
        test_url.scheme in ("http", "https")
        and ref_url.netloc == test_url.netloc
        and test_url.path.startswith("/")
    )


# Kullanıcı giriş işlemi
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    login_form = LoginForm()
    registration_form = RegistrationForm()
    next_param = request.args.get("next") or request.form.get("next")
    safe_next = next_param if _is_safe_redirect(next_param) else None
    accept_header = request.headers.get("Accept", "")
    wants_json = request.headers.get("X-Requested-With") == "XMLHttpRequest" or (
        "application/json" in accept_header and "text/html" not in accept_header
    )

    # Kullanıcı zaten giriş yapmışsa hedefe ya da dashboard'a yönlendirir
    if current_user.is_authenticated:
        return redirect(safe_next or url_for("main.dashboard"))

    if request.method == "GET":
        if wants_json:
            return jsonify({"status": "unauthorized", "message": "Login required", "next": safe_next}), 401
        modal_target = url_for("main.index", auth="login")
        if safe_next:
            modal_target = url_for("main.index", auth="login", next=safe_next)
        return redirect(modal_target)

    if request.method == "POST":
        action = request.form.get("action")
        # Giriş işlemi
        if action == "login" and login_form.validate_on_submit():
            login_identifier = login_form.username.data.strip()
            user = User.query.filter(
                or_(
                    User.username == login_identifier,
                    func.lower(User.email) == login_identifier.lower(),
                )
            ).first()
            if user and user.check_password(login_form.password.data):
                login_user(user)
                log_audit_event(user=user, action="login_success", target_type="user", target_id=user.id)
                flash("Login Successful.", "success")
                redirect_target = safe_next or url_for("main.dashboard")
                if wants_json:
                    return jsonify({"status": "success", "message": "Login Successful.", "redirect": redirect_target})
                return redirect(redirect_target)

            error_message = "Wrong username or password."
            log_audit_event(user=user, action="login_failed", target_type="user", target_id=user.id if user else None)
            if wants_json:
                return jsonify({"status": "error", "message": error_message}), 401
            flash(error_message, "danger")
        # Kayıt işlemi
        elif action == "register" and registration_form.validate_on_submit():
            user = User(username=registration_form.username.data, email=registration_form.email.data, role="student")
            user.set_password(registration_form.password.data)
            db.session.add(user)
            db.session.commit()
            log_audit_event(user=user, action="registration", target_type="user", target_id=user.id)
            success_message = "Registration successful, you can login now."
            login_prompt = url_for("main.index", auth="login")
            if safe_next:
                login_prompt = url_for("main.index", auth="login", next=safe_next)
            if wants_json:
                return jsonify({"status": "success", "message": success_message, "redirect": login_prompt})
            flash(success_message, "success")
            return redirect(login_prompt)

        error_messages = []
        for field, errors in registration_form.errors.items():
            for error in errors:
                error_messages.append(f"Error in {getattr(registration_form, field).label.text}: {error}")
        for field, errors in login_form.errors.items():
            for error in errors:
                error_messages.append(error)
        message = error_messages[0] if error_messages else "Invalid submission."
        if wants_json:
            return jsonify({"status": "error", "message": message}), 400
        for msg in error_messages or [message]:
            flash(msg, "danger")

    fallback_target = url_for("main.index", auth="login")
    if safe_next:
        fallback_target = url_for("main.index", auth="login", next=safe_next)
    return redirect(fallback_target)


# Kullanıcı çıkış işlemi
@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    log_audit_event(user=current_user, action="logout", target_type="user", target_id=current_user.id)
    logout_user()
    flash("Logout successful.", "info")
    return redirect(url_for("auth.login"))
