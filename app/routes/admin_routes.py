# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user
from app.models import User, Club, Membership, AuditLog
from app.forms import UserEditForm
from app.core.extensions import db
from app.core.decorators import main_admin_required
from app.core.audit import log_audit_event

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# admin panelinde edit user ve delete user işlemleri yapılır
@admin_bp.route("/users")
@login_required
@main_admin_required
def list_users():
    users = User.query.all()
    return render_template("admin/user_list.html", users=users)


# admin panelinde user edit işlemi yapılır
@admin_bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
@main_admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    form = UserEditForm(obj=user)
    if form.validate_on_submit():
        role_changed = user.role != form.role.data
        user.role = form.role.data
        if form.password.data:
            user.set_password(form.password.data)
        db.session.commit()
        if role_changed:
            log_audit_event(user=current_user, action="user_role_changed", target_type="user", target_id=user.id, details=f"{user.username} -> {user.role}")
        flash("User updated successfully.", "success")
        return redirect(url_for("admin.list_users"))
    return render_template("admin/user_edit.html", form=form, user=user)


# admin panelinde user delete işlemi yapılır
@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@login_required
@main_admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("admin.list_users"))
    db.session.delete(user)
    db.session.commit()
    log_audit_event(user=current_user, action="user_deleted", target_type="user", target_id=user_id, details=user.username)
    flash("User deleted successfully.", "success")
    return redirect(url_for("admin.list_users"))


@admin_bp.route("/queues")
@login_required
@main_admin_required
def queues():
    pending_clubs = Club.query.filter_by(is_approved=False).all()
    pending_memberships = (
        Membership.query.filter_by(is_approved=False)
        .order_by(Membership.joined_at.desc())
        .all()
    )
    return render_template("admin/queues.html", pending_clubs=pending_clubs, pending_memberships=pending_memberships)


@admin_bp.route("/audit")
@login_required
@main_admin_required
def audit_log():
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(200).all()
    return render_template("admin/audit.html", logs=logs)
