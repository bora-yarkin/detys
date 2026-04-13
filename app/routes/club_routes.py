# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import os
import uuid
from datetime import datetime
from flask import Blueprint, render_template, redirect, request, url_for, flash, abort, jsonify, current_app, send_from_directory
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.models import Club, ClubMessage, Membership, User
from app.forms import ClubCreationForm, ClubMessageForm
from app.core.extensions import db
from app.core.decorators import admin_or_manager_required
from app.core.notifications import send_notification
from app.core.realtime import push_event
from app.core.security import sanitize_html
from app.core.audit import log_audit_event

ALLOWED_ATTACHMENT_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "gif", "txt", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "zip"}

club_bp = Blueprint("club", __name__)


# Kulüp listesini görüntüler
@club_bp.route("/")
@login_required
def club_list():
    # Tüm kulüpleri sorgular
    clubs = Club.query.filter_by(is_approved=True).all()
    pending = []
    if current_user.is_authenticated and current_user.is_main_admin:
        pending = Club.query.filter_by(is_approved=False).all()
    # Kulüp listesini club/club_list.html şablonuna gönderir
    return render_template("club/club_list.html", clubs=clubs, pending=pending)


# Kulüp detaylarını görüntüler ve mesaj gönderir
@club_bp.route("/<int:club_id>", methods=["GET", "POST"])
@login_required
def club_detail(club_id):
    # Belirtilen ID'ye sahip kulübü veritabanından sorgular, yoksa 404 hatası döner
    club = Club.query.get_or_404(club_id)
    if not club.is_approved and not (current_user.is_main_admin or club.president_id == current_user.id):
        abort(404)
    is_member = False
    membership = None
    # Kullanıcı giriş yapmışsa üyelik durumunu kontrol eder
    if current_user.is_authenticated:
        membership = Membership.query.filter_by(user_id=current_user.id, club_id=club.id).first()
        is_member = membership is not None and membership.is_approved

    return render_template("club/club_detail.html", club=club, is_member=is_member, membership=membership)


# Yeni kulüp oluşturur
@club_bp.route("/create", methods=["GET", "POST"])
@login_required
@admin_or_manager_required
def create_club():
    form = ClubCreationForm()
    # Form gönderildiğinde ve doğrulama başarılı olduğunda
    if form.validate_on_submit():
        # Yeni kulüp oluşturur ve veritabanına ekler
        is_admin = current_user.is_main_admin
        description = sanitize_html(form.description.data)
        club = Club(
            name=form.name.data,
            description=description,
            contact_email=form.contact_email.data,
            president_id=current_user.id,
            is_approved=is_admin,
        )
        db.session.add(club)
        db.session.flush()
        # Manager auto-membership
        membership = Membership(user_id=current_user.id, club_id=club.id, is_approved=True, joined_at=datetime.utcnow(), last_read_message_at=datetime.utcnow())
        db.session.merge(membership)
        db.session.commit()
        if not is_admin:
            # notify admins for approval
            admins = User.query.filter_by(is_main_admin=True).all()
            for admin in admins:
                send_notification(user_id=admin.id, message=f"Club approval needed: {club.name}", notification_type="warning")
        flash("Club created successfully!" if is_admin else "Club submitted for approval.", "success")
        return redirect(url_for("club.club_list"))
    # Kulüp oluşturma formunu club/create_club.html şablonuna gönderir
    return render_template("club/create_club.html", form=form, is_edit=False)


@club_bp.route("/<int:club_id>/approve", methods=["POST"])
@login_required
def approve_club(club_id):
    if not current_user.is_main_admin:
        abort(403)
    club = Club.query.get_or_404(club_id)
    club.is_approved = True
    membership = Membership.query.filter_by(user_id=club.president_id, club_id=club.id).first()
    if membership:
        membership.is_approved = True
    else:
        db.session.add(
            Membership(
                user_id=club.president_id,
                club_id=club.id,
                is_approved=True,
                joined_at=datetime.utcnow(),
                last_read_message_at=datetime.utcnow(),
            )
        )
    db.session.commit()
    log_audit_event(user=current_user, action="club_approved", target_type="club", target_id=club.id)
    send_notification(
        user_id=club.president_id,
        message=f"Your club '{club.name}' has been approved.",
        notification_type="success",
        pref_field="receive_membership_notifications",
    )
    flash("Club approved and published.", "success")
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if wants_json:
        return jsonify({"status": "success", "message": "Club approved", "club_id": club.id})
    return redirect(url_for("club.club_list"))


@club_bp.route("/<int:club_id>/reject", methods=["POST"])
@login_required
def reject_club(club_id):
    if not current_user.is_main_admin:
        abort(403)
    club = Club.query.get_or_404(club_id)
    president_id = club.president_id
    if club.is_approved:
        flash("Club is already approved.", "info")
        return redirect(url_for("club.club_list"))
    try:
        db.session.delete(club)
        db.session.commit()
        log_audit_event(user=current_user, action="club_rejected", target_type="club", target_id=club_id)
        send_notification(
            user_id=president_id,
            message=f"Club submission rejected: {club.name}",
            notification_type="warning",
            pref_field="receive_membership_notifications",
        )
        flash("Club rejected and removed.", "success")
    except Exception as exc:
        db.session.rollback()
        flash(f"Error rejecting club: {exc}", "danger")
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if wants_json:
        return jsonify({"status": "success", "message": "Club rejected", "club_id": club_id})
    return redirect(url_for("club.club_list"))


# Kulüp bilgilerini düzenler
@club_bp.route("/<int:club_id>/edit", methods=["GET", "POST"])
@login_required
@admin_or_manager_required
def edit_club(club_id):
    # Belirtilen ID'ye sahip kulübü veritabanından sorgular, yoksa 404 hatası döner
    club = Club.query.get_or_404(club_id)
    # Kullanıcı kulüp başkanı değilse veya ana yönetici değilse 403 hatası döner
    if club.president_id != current_user.id and not current_user.is_main_admin:
        abort(403)
    form = ClubCreationForm(obj=club, club_id=club_id)
    if request.method == "GET":
        form.description.data = sanitize_html(form.description.data)
    # Form gönderildiğinde ve doğrulama başarılı olduğunda
    if form.validate_on_submit():
        # Kulüp bilgilerini günceller ve değişiklikleri veritabanına kaydeder
        club.name = form.name.data
        club.description = sanitize_html(form.description.data)
        club.contact_email = form.contact_email.data
        db.session.commit()
        flash("Club updated successfully!", "success")
        return redirect(url_for("club.club_detail", club_id=club_id))
    # Kulüp düzenleme formunu club/edit_club.html şablonuna gönderir
    return render_template("club/edit_club.html", form=form, is_edit=True, club=club)


# Kulübü siler
@club_bp.route("/<int:club_id>/delete", methods=["POST"])
@login_required
@admin_or_manager_required
def delete_club(club_id):
    # Belirtilen ID'ye sahip kulübü veritabanından sorgular, yoksa 404 hatası döner
    club = Club.query.get_or_404(club_id)
    # Kullanıcı kulüp başkanı değilse veya ana yönetici değilse 403 hatası döner
    if club.president_id != current_user.id and not current_user.is_main_admin:
        abort(403)
    try:
        # Kulübü veritabanından siler
        db.session.delete(club)
        db.session.commit()
        log_audit_event(user=current_user, action="club_deleted", target_type="club", target_id=club_id, details=club.name)
        flash("Club deleted successfully!", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error deleting club: {str(e)}", "danger")
    # Kulüp listesine yönlendirir
    return redirect(url_for("club.club_list"))


# Kulübe katılma isteği gönderir
@club_bp.route("/<int:club_id>/join", methods=["POST"])
@login_required
def join_club(club_id):
    club = Club.query.get_or_404(club_id)
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if not club.is_approved and not (current_user.is_main_admin or club.president_id == current_user.id):
        message = "This club is awaiting admin approval."
        if wants_json:
            return jsonify({"status": "warning", "message": message}), 403
        flash(message, "warning")
        return redirect(url_for("club.club_list"))
    existing_membership = Membership.query.filter_by(user_id=current_user.id, club_id=club.id).first()

    if existing_membership:
        message = "You have already requested to join or are a member of this club."
        status = "info"
    else:
        membership = Membership(user_id=current_user.id, club_id=club.id)
        db.session.add(membership)
        db.session.commit()
        send_notification(
            user_id=club.president_id,
            message=f"New membership request for {club.name} from {current_user.username}.",
            notification_type="info",
            pref_field="receive_membership_notifications",
        )
        message = "Membership request sent to the club manager."
        status = "success"

    if wants_json:
        return jsonify({"status": status, "message": message, "membership": "pending"})

    flash(message, status)
    return redirect(url_for("club.club_detail", club_id=club_id))


def _ensure_member(club_id, require_approved=True):
    club = Club.query.get_or_404(club_id)
    membership = Membership.query.filter_by(user_id=current_user.id, club_id=club_id).first()
    is_manager = club.president_id == current_user.id or current_user.is_main_admin
    if not club.is_approved and not is_manager:
        abort(403)
    if not membership and is_manager:
        membership = Membership(user_id=current_user.id, club_id=club_id, is_approved=True, joined_at=datetime.utcnow(), last_read_message_at=datetime.utcnow())
        db.session.add(membership)
        db.session.commit()
    if not membership or (require_approved and not membership.is_approved):
        abort(403)
    return club, membership


def _save_attachment(file, club_id):
    if not file:
        return None, None, None
    filename = secure_filename(file.filename)
    if not filename:
        return None, None, None
    ext = filename.rsplit(".", 1)[1].lower() if "." in filename else ""
    if ext not in ALLOWED_ATTACHMENT_EXTENSIONS:
        return None, None, "File type not allowed for club messages."
    upload_dir = os.path.join(current_app.instance_path, "uploads", "club_messages", str(club_id))
    os.makedirs(upload_dir, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}_{filename}"
    filepath = os.path.join(upload_dir, unique_name)
    file.save(filepath)
    rel_path = os.path.relpath(filepath, current_app.instance_path)
    return rel_path, filename, None


@club_bp.route("/<int:club_id>/messages", methods=["POST"])
@login_required
def post_club_message(club_id):
    club, membership = _ensure_member(club_id)
    content = (request.form.get("content") or "").strip()
    attachment = request.files.get("file")
    if not content and not attachment:
        return jsonify({"status": "danger", "message": "Message or attachment is required."}), 400

    attachment_path, attachment_name, attachment_error = _save_attachment(attachment, club_id)
    if attachment_error:
        return jsonify({"status": "danger", "message": attachment_error}), 400
    message = ClubMessage(
        club_id=club.id,
        user_id=current_user.id,
        content=content or (attachment_name or "Attachment"),
        attachment_path=attachment_path,
        attachment_name=attachment_name,
    )
    db.session.add(message)
    db.session.commit()

    # Notify approved members except author
    approved_members = (
        Membership.query.filter_by(club_id=club.id, is_approved=True)
        .filter(Membership.user_id != current_user.id)
        .all()
    )
    snippet = (content or attachment_name or "New message")[:120]
    for member in approved_members:
        send_notification(
            user_id=member.user_id,
            message=f"{club.name}: {snippet}",
            notification_type="info",
        )

    attachment_url = (
        url_for("club.get_club_message_file", club_id=club.id, filename=os.path.basename(attachment_path))
        if attachment_path
        else None
    )
    recipients = [member.user_id for member in approved_members] + [current_user.id]
    push_event(
        recipients,
        {
            "type": "club_message",
            "payload": {
                "id": message.id,
                "club_id": club.id,
                "club_name": club.name,
                "content": message.content,
                "user": current_user.username,
                "user_id": current_user.id,
                "timestamp": message.timestamp.isoformat(),
                "attachment": attachment_url,
                "attachment_name": attachment_name,
            },
        },
    )

    return jsonify(
        {
          "status": "success",
          "message": "Message sent",
          "payload": {
            "id": message.id,
            "content": message.content,
            "user": current_user.username,
            "timestamp": message.timestamp.isoformat(),
            "attachment": attachment_path,
            "attachment_name": attachment_name,
          },
        }
    )


@club_bp.route("/<int:club_id>/messages/feed")
@login_required
def club_messages_feed(club_id):
    club, membership = _ensure_member(club_id, require_approved=True)
    since = request.args.get("since", type=int)
    query = ClubMessage.query.filter_by(club_id=club.id).order_by(ClubMessage.timestamp.asc())
    if since:
        query = query.filter(ClubMessage.id > since)
    messages = query.limit(200).all()
    payload = []
    for msg in messages:
        attachment_url = None
        if msg.attachment_path:
            attachment_url = url_for("club.get_club_message_file", club_id=club.id, filename=os.path.basename(msg.attachment_path))
        payload.append(
            {
                "id": msg.id,
                "content": msg.content,
                "user": msg.user.username if msg.user else "Unknown",
                "user_id": msg.user_id,
                "timestamp": msg.timestamp.isoformat(),
                "attachment": attachment_url,
                "attachment_name": msg.attachment_name,
            }
        )
    return jsonify({"messages": payload, "last_read": (membership.last_read_message_at.isoformat() if membership.last_read_message_at else None)})


@club_bp.route("/<int:club_id>/messages/read", methods=["POST"])
@login_required
def mark_club_messages_read(club_id):
    _, membership = _ensure_member(club_id, require_approved=True)
    membership.last_read_message_at = datetime.utcnow()
    db.session.commit()
    push_event(
        current_user.id,
        {"type": "club_read_state", "payload": {"club_id": club_id}},
    )
    return jsonify({"status": "success"})


@club_bp.route("/<int:club_id>/messages/files/<path:filename>")
@login_required
def get_club_message_file(club_id, filename):
    _ensure_member(club_id, require_approved=True)
    upload_dir = os.path.join(current_app.instance_path, "uploads", "club_messages", str(club_id))
    return send_from_directory(upload_dir, filename, as_attachment=True)


@club_bp.route("/messages/hub")
@login_required
def club_message_hub():
    memberships = (
        Membership.query.filter_by(user_id=current_user.id, is_approved=True)
        .join(Club, Club.id == Membership.club_id)
        .order_by(Club.name.asc())
        .all()
    )
    return render_template("club/message_hub.html", memberships=memberships)


@club_bp.route("/messages/unread_counts")
@login_required
def club_unread_counts():
    memberships = Membership.query.filter_by(user_id=current_user.id, is_approved=True).all()
    counts = []
    for mem in memberships:
        last_read = mem.last_read_message_at or datetime.min
        missed = (
            ClubMessage.query.filter(
                ClubMessage.club_id == mem.club_id,
                ClubMessage.timestamp > last_read,
                ClubMessage.user_id != current_user.id,
            )
            .count()
        )
        counts.append({"club_id": mem.club_id, "missed": missed})
    return jsonify({"counts": counts})


# Kulüp üyelerini yönetir
@club_bp.route("/<int:club_id>/members")
@login_required
@admin_or_manager_required
def manage_members(club_id):
    # Belirtilen ID'ye sahip kulübü veritabanından sorgular, yoksa 404 hatası döner
    club = Club.query.get_or_404(club_id)
    # Kullanıcı kulüp başkanı değilse veya ana yönetici değilse 403 hatası döner
    if club.president_id != current_user.id and not current_user.is_main_admin:
        abort(403)
    # Onay bekleyen ve onaylanmış üyelikleri sorgular
    pending_members = Membership.query.filter_by(club_id=club_id, is_approved=False).all()
    approved_members = Membership.query.filter_by(club_id=club_id, is_approved=True).all()
    # Üyelik bilgilerini club/manage_members.html şablonuna gönderir
    return render_template("club/manage_members.html", club=club, pending_members=pending_members, approved_members=approved_members)


# Üyelik isteğini onaylar
@club_bp.route("/<int:club_id>/approve/<int:user_id>", methods=["POST"])
@login_required
@admin_or_manager_required
def approve_member(club_id, user_id):
    # Belirtilen ID'ye sahip kulübü veritabanından sorgular, yoksa 404 hatası döner
    club = Club.query.get_or_404(club_id)
    # Kullanıcı kulüp başkanı değilse veya ana yönetici değilse 403 hatası döner
    if club.president_id != current_user.id and not current_user.is_main_admin:
        abort(403)
    # Belirtilen kullanıcıya ait üyelik isteğini sorgular, yoksa 404 hatası döner
    membership = Membership.query.filter_by(club_id=club_id, user_id=user_id).first_or_404()
    # Üyelik isteğini onaylar ve değişiklikleri veritabanına kaydeder
    membership.is_approved = True
    db.session.commit()
    flash("Member approved successfully.", "success")
    # Kullanıcıya bildirim gönderir
    send_notification(
        user_id=user_id,
        message=f"Your membership request for {club.name} has been approved!",
        notification_type="success",
        pref_field="receive_membership_notifications",
    )
    log_audit_event(user=current_user, action="membership_approved", target_type="club", target_id=club_id, details=f"user {user_id}")
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if wants_json:
        return jsonify({"status": "success", "message": "Member approved", "user_id": user_id, "club_id": club_id})
    # Üye yönetim sayfasına yönlendirir
    return redirect(url_for("club.manage_members", club_id=club_id))


# Üyeyi kulüpten çıkarır
@club_bp.route("/<int:club_id>/remove/<int:user_id>", methods=["POST"])
@login_required
@admin_or_manager_required
def remove_member(club_id, user_id):
    # Belirtilen ID'ye sahip kulübü veritabanından sorgular, yoksa 404 hatası döner
    club = Club.query.get_or_404(club_id)
    # Kullanıcı kulüp başkanı değilse veya ana yönetici değilse 403 hatası döner
    if club.president_id != current_user.id and not current_user.is_main_admin:
        abort(403)
    # Belirtilen kullanıcıya ait üyeliği sorgular, yoksa 404 hatası döner
    membership = Membership.query.filter_by(club_id=club_id, user_id=user_id).first_or_404()
    was_approved = membership.is_approved
    username = membership.user.username if membership.user else ""
    # Üyeliği veritabanından siler ve değişiklikleri kaydeder
    db.session.delete(membership)
    db.session.commit()
    send_notification(
        user_id=user_id,
        message=f"Your membership for {club.name} has been {'removed' if was_approved else 'rejected'}.",
        notification_type="warning",
        pref_field="receive_membership_notifications",
    )
    log_audit_event(
        user=current_user,
        action="membership_removed" if was_approved else "membership_rejected",
        target_type="club",
        target_id=club_id,
        details=f"user {user_id} {username}",
    )
    flash("Member removed successfully.", "success")
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if wants_json:
        return jsonify({"status": "success", "message": "Member removed", "user_id": user_id, "club_id": club_id})
    # Üye yönetim sayfasına yönlendirir
    return redirect(url_for("club.manage_members", club_id=club_id))
