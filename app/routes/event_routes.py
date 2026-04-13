# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

from flask import Blueprint, abort, render_template, redirect, request, url_for, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
import base64
import io
import secrets
import qrcode
from app.core.notifications import send_notification
from app.models import Category, Club, Event, EventAttendance, EventFeedback, Membership
from app.forms import EventForm, EventFeedbackForm
from app.core.extensions import db
from app.core.decorators import admin_or_manager_required
from app.core.security import sanitize_html
from app.core.audit import log_audit_event

event_bp = Blueprint("event", __name__)


def _parse_dt(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        return None


def _ensure_check_in_code(attendance: EventAttendance) -> str:
    if attendance.check_in_code:
        return attendance.check_in_code
    attendance.check_in_code = secrets.token_urlsafe(16)
    db.session.commit()
    return attendance.check_in_code


def _qr_data_uri(payload: str) -> str:
    """Return a base64 PNG for the given payload."""
    qr = qrcode.QRCode(box_size=4, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return "data:image/png;base64," + base64.b64encode(buffer.read()).decode("utf-8")


# Etkinlik listesini görüntüler
@event_bp.route("/")
def event_list():
    # Kategori ID'sini sorgu parametresinden alır
    category_id = request.args.get("category_id", type=int)
    # Etkinlikleri tarihine göre sıralayarak sorgular
    query = Event.query.join(Club).filter(Club.is_approved == True).order_by(Event.date.asc())

    # Eğer kategori ID'si varsa, etkinlikleri bu kategoriye göre filtreler
    if category_id:
        query = query.filter(Event.category_id == category_id)

    events = query.all()
    categories = Category.query.order_by(Category.name.asc()).all()
    # Etkinlik ve kategori listesini event/event_list.html şablonuna gönderir
    return render_template("event/event_list.html", events=events, categories=categories, selected_category_id=category_id)


# Yeni etkinlik oluşturur
@event_bp.route("/create", methods=["GET", "POST"])
@login_required
@admin_or_manager_required
def create_event():
    form = EventForm()
    # Kullanıcının yönettiği kulüpleri sorgular
    if current_user.is_main_admin:
        managed_clubs = Club.query.filter_by(is_approved=True).all()
    else:
        managed_clubs = Club.query.filter_by(president_id=current_user.id, is_approved=True).all()
    if not managed_clubs:
        flash("You need an approved club before creating events.", "warning")
        return redirect(url_for("club.club_list"))
    form.club_id.choices = [(club.id, club.name) for club in managed_clubs]

    categories = Category.query.order_by(Category.name.asc()).all()
    form.category_id.choices = [(c.id, c.name) for c in categories]

    prefill_club_id = request.args.get("club_id", type=int)
    if request.method == "GET" and prefill_club_id and any(c.id == prefill_club_id for c in managed_clubs):
        form.club_id.data = prefill_club_id

    if form.validate_on_submit():
        # Formdan alınan tarih ve saat bilgisini datetime nesnesine dönüştürür
        event_date = _parse_dt(form.date.data)
        opens_at = _parse_dt(form.registration_opens_at.data)
        closes_at = _parse_dt(form.registration_closes_at.data)
        if not event_date:
            flash("Provide a valid event date/time.", "danger")
            return render_template("event/create_event.html", form=form)
        if opens_at and closes_at and opens_at > closes_at:
            flash("Registration open time must be before the close time.", "danger")
            return render_template("event/create_event.html", form=form)
        if closes_at and closes_at > event_date:
            flash("Registration close time must be on/before the event time.", "danger")
            return render_template("event/create_event.html", form=form)
        # Yeni etkinlik oluşturur ve veritabanına ekler
        description = sanitize_html(form.description.data)
        event = Event(
            title=form.title.data,
            description=description,
            date=event_date,
            location=form.location.data,
            capacity=form.capacity.data,
            club_id=form.club_id.data,
            category_id=form.category_id.data,
            registration_opens_at=opens_at,
            registration_closes_at=closes_at,
        )
        db.session.add(event)
        db.session.commit()
        # Notify approved club members about the new event
        members = Membership.query.filter_by(club_id=event.club_id, is_approved=True).all()
        for mem in members:
            if mem.user_id == current_user.id:
                continue
            send_notification(
                user_id=mem.user_id,
                message=f"New event: {event.title} on {event.date.strftime('%Y-%m-%d %H:%M')}",
                notification_type="info",
                pref_field="receive_event_notifications",
            )
        flash("Event created successfully!", "success")
        return redirect(url_for("club.club_detail", club_id=event.club_id))
    # Etkinlik oluşturma formunu event/create_event.html şablonuna gönderir
    return render_template("event/create_event.html", form=form)


# Etkinlik detaylarını görüntüler
@event_bp.route("/<int:event_id>")
def event_detail(event_id):
    # Belirtilen ID'ye sahip etkinliği veritabanından sorgular, yoksa 404 hatası döner
    event = Event.query.get_or_404(event_id)
    if event.club and not event.club.is_approved and not (current_user.is_authenticated and (current_user.is_main_admin or event.club.president_id == current_user.id)):
        abort(404)
    is_registered = False
    status = None
    can_provide_feedback = False
    feedback_submitted = False
    average_rating = None
    registration_state = "open"
    now = datetime.utcnow()
    if event.registration_opens_at and now < event.registration_opens_at:
        registration_state = "not_open"
    if event.registration_closes_at and now > event.registration_closes_at:
        registration_state = "closed"

    # Kullanıcı giriş yapmışsa katılım durumunu kontrol eder
    if current_user.is_authenticated:
        attendance = EventAttendance.query.filter_by(user_id=current_user.id, event_id=event.id).first()
        if attendance:
            is_registered = True
            status = attendance.status
            if status == "confirmed":
                existing_feedback = EventFeedback.query.filter_by(user_id=current_user.id, event_id=event.id).first()
                if existing_feedback:
                    feedback_submitted = True
                else:
                    can_provide_feedback = True

    # Etkinliğin ortalama puanını hesaplar
    average_rating = db.session.query(db.func.avg(EventFeedback.rating)).filter_by(event_id=event.id).scalar()
    if average_rating:
        average_rating = round(average_rating, 1)

    # Etkinlik detaylarını event/event_detail.html şablonuna gönderir
    return render_template(
        "event/event_detail.html",
        event=event,
        is_registered=is_registered,
        status=status,
        can_provide_feedback=can_provide_feedback,
        feedback_submitted=feedback_submitted,
        average_rating=average_rating,
        registration_state=registration_state,
    )


@event_bp.route("/<int:event_id>/badge")
@login_required
def event_badge(event_id):
    event = Event.query.get_or_404(event_id)
    attendance = EventAttendance.query.filter_by(event_id=event.id, user_id=current_user.id, status="confirmed").first()
    if not attendance:
        flash("You need a confirmed registration to view your badge.", "warning")
        return redirect(url_for("event.event_detail", event_id=event.id))
    code = _ensure_check_in_code(attendance)
    payload_url = url_for("event.checkin_with_code", code=code, event_id=event.id, _external=True)
    qr_uri = _qr_data_uri(payload_url)
    return render_template("event/badge.html", event=event, qr_uri=qr_uri, code=code)


@event_bp.route("/checkin")
@login_required
def checkin_with_code():
    code = request.args.get("code")
    event_id = request.args.get("event_id", type=int)
    if not code or not event_id:
        abort(400)
    event = Event.query.get_or_404(event_id)
    if not (current_user.is_main_admin or event.club.president_id == current_user.id):
        abort(403)
    attendance = EventAttendance.query.filter_by(event_id=event.id, check_in_code=code).first()
    if not attendance:
        abort(404)
    attendance.status = "confirmed"
    attendance.check_in_at = datetime.utcnow()
    db.session.commit()
    log_audit_event(user=current_user, action="check_in", target_type="event_attendance", target_id=attendance.user_id, details=f"Event {event.title}")
    send_notification(
        user_id=attendance.user_id,
        message=f"Checked in for '{event.title}'.",
        notification_type="success",
        pref_field="receive_event_notifications",
    )
    if request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"]:
        return jsonify({"status": "success", "message": "Attendee checked in."})
    flash("Attendee checked in.", "success")
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if wants_json:
        return jsonify({"status": "success", "message": "Checked in", "user_id": attendance.user_id, "event_id": event.id})
    return redirect(url_for("event.manage_attendees", event_id=event.id))


@event_bp.route("/<int:event_id>/checkin/manual/<int:user_id>", methods=["POST"])
@login_required
@admin_or_manager_required
def checkin_manual(event_id, user_id):
    event = Event.query.get_or_404(event_id)
    if not (current_user.is_main_admin or event.club.president_id == current_user.id):
        abort(403)
    attendance = EventAttendance.query.filter_by(event_id=event.id, user_id=user_id).first_or_404()
    attendance.status = "confirmed"
    attendance.check_in_at = datetime.utcnow()
    if not attendance.check_in_code:
        attendance.check_in_code = secrets.token_urlsafe(16)
    db.session.commit()
    log_audit_event(user=current_user, action="check_in_manual", target_type="event_attendance", target_id=user_id, details=f"Event {event.title}")
    send_notification(
        user_id=user_id,
        message=f"Checked in for '{event.title}'.",
        notification_type="success",
        pref_field="receive_event_notifications",
    )
    flash("Attendee marked as checked-in.", "success")
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if wants_json:
        return jsonify({"status": "success", "message": "Checked in", "user_id": user_id, "event_id": event_id})
    return redirect(url_for("event.manage_attendees", event_id=event_id))


# Etkinlik kaydını iptal eder
@event_bp.route("/<int:event_id>/cancel_registration", methods=["POST"])
@login_required
def cancel_registration(event_id):
    event = Event.query.get_or_404(event_id)
    if event.club and not event.club.is_approved:
        abort(404)
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    attendance = EventAttendance.query.filter_by(user_id=current_user.id, event_id=event.id).first()
    if attendance:
        db.session.delete(attendance)
        db.session.commit()
        message = "Your registration has been canceled."
        tone = "success"
    else:
        message = "You are not registered for this event."
        tone = "warning"
    if wants_json:
        return jsonify({"status": tone, "message": message, "attendance_status": None})
    flash(message, tone)
    return redirect(url_for("event.event_detail", event_id=event_id))


# Etkinlik katılımcılarını yönetir
@event_bp.route("/<int:event_id>/manage_attendees")
@login_required
@admin_or_manager_required
def manage_attendees(event_id):
    # Belirtilen ID'ye sahip etkinliği veritabanından sorgular, yoksa 404 hatası döner
    event = Event.query.get_or_404(event_id)
    if not can_edit_or_delete_event(event):
        abort(403)
    # Onaylanmış ve bekleyen katılımcıları sorgular
    confirmed_attendees = EventAttendance.query.filter_by(event_id=event.id, status="confirmed").all()
    waiting_attendees = EventAttendance.query.filter_by(event_id=event.id, status="waiting").all()
    # Katılımcı bilgilerini event/manage_attendees.html şablonuna gönderir
    return render_template("event/manage_attendees.html", event=event, confirmed_attendees=confirmed_attendees, waiting_attendees=waiting_attendees)


# Etkinliğe kayıt olur
@event_bp.route("/<int:event_id>/register", methods=["POST"])
@login_required
def register_event(event_id):
    event = Event.query.get_or_404(event_id)
    if event.club and not event.club.is_approved:
        abort(404)
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    now = datetime.utcnow()
    if event.registration_opens_at and now < event.registration_opens_at:
        message = "Registration has not opened yet."
        if wants_json:
            return jsonify({"status": "warning", "message": message, "attendance_status": None}), 403
        flash(message, "warning")
        return redirect(url_for("event.event_detail", event_id=event_id))
    if event.registration_closes_at and now > event.registration_closes_at:
        message = "Registration is closed for this event."
        if wants_json:
            return jsonify({"status": "danger", "message": message, "attendance_status": None}), 403
        flash(message, "danger")
        return redirect(url_for("event.event_detail", event_id=event_id))
    existing_attendance = EventAttendance.query.filter_by(user_id=current_user.id, event_id=event.id).first()
    status = None
    if existing_attendance:
        message = "You have already registered for this event."
        status = existing_attendance.status
        tone = "info"
    else:
        confirmed_attendees = EventAttendance.query.filter_by(event_id=event.id, status="confirmed").count()
        if confirmed_attendees < event.capacity:
            status = "confirmed"
            message = "You have successfully registered for the event."
            tone = "success"
        else:
            status = "waiting"
            message = "The event is full. You have been added to the waiting list."
            tone = "info"
        attendance = EventAttendance(user_id=current_user.id, event_id=event.id, status=status)
        if status == "confirmed":
            attendance.check_in_code = secrets.token_urlsafe(16)
        db.session.add(attendance)
        db.session.commit()
        if status == "confirmed":
            message = f"You have been confirmed for the event '{event.title}'."
            notification_type = "success"
        else:
            message = f"The event '{event.title}' is full. You have been added to the waiting list."
            notification_type = "info"
        send_notification(
            user_id=current_user.id,
            message=message,
            notification_type=notification_type,
            pref_field="receive_event_notifications",
        )
    if wants_json:
        return jsonify({"status": tone, "message": message, "attendance_status": status})
    flash(message, tone)
    return redirect(url_for("event.event_detail", event_id=event_id))


# Etkinlik geri bildirimi gönderir
@event_bp.route("/<int:event_id>/feedback", methods=["GET", "POST"])
@login_required
def submit_feedback(event_id):
    # Belirtilen ID'ye sahip etkinliği veritabanından sorgular, yoksa 404 hatası döner
    event = Event.query.get_or_404(event_id)
    # Kullanıcının etkinliğe katılım durumunu kontrol eder
    attendance = EventAttendance.query.filter_by(user_id=current_user.id, event_id=event.id, status="confirmed").first()
    if not attendance:
        flash("You can only provide feedback for events you attended.", "warning")
        return redirect(url_for("event.event_detail", event_id=event_id))
    # Kullanıcının mevcut geri bildirimi olup olmadığını kontrol eder
    existing_feedback = EventFeedback.query.filter_by(user_id=current_user.id, event_id=event.id).first()
    if existing_feedback:
        flash("You have already submitted feedback for this event.", "info")
        return redirect(url_for("event.event_detail", event_id=event_id))
    form = EventFeedbackForm(event_id=event_id)
    if form.validate_on_submit():
        # Yeni geri bildirim oluşturur ve veritabanına ekler
        feedback = EventFeedback(event_id=event.id, user_id=current_user.id, rating=form.rating.data, comment=form.comment.data)
        db.session.add(feedback)
        db.session.commit()
        if event.club and event.club.president_id != current_user.id:
            send_notification(
                user_id=event.club.president_id,
                message=f"New feedback submitted for '{event.title}'.",
                notification_type="info",
                pref_field="receive_feedback_notifications",
            )
        flash("Thank you for your feedback!", "success")
        return redirect(url_for("event.event_detail", event_id=event_id))
    # Geri bildirim formunu event/submit_feedback.html şablonuna gönderir
    return render_template("event/submit_feedback.html", form=form, event=event)


# Etkinliği düzenleme veya silme yetkisini kontrol eder
def can_edit_or_delete_event(event):
    return current_user.is_main_admin or (event.club and event.club.president_id == current_user.id)


# Etkinlik bilgilerini düzenler
@event_bp.route("/<int:event_id>/edit", methods=["GET", "POST"])
@login_required
def edit_event(event_id):
    # Belirtilen ID'ye sahip etkinliği veritabanından sorgular, yoksa 404 hatası döner
    event = Event.query.get_or_404(event_id)
    if not can_edit_or_delete_event(event):
        abort(403)

    form = EventForm(obj=event)
    if request.method == "GET":
        form.description.data = sanitize_html(form.description.data)
        if event.registration_opens_at:
            form.registration_opens_at.data = event.registration_opens_at.strftime("%Y-%m-%dT%H:%M")
        if event.registration_closes_at:
            form.registration_closes_at.data = event.registration_closes_at.strftime("%Y-%m-%dT%H:%M")

    if current_user.is_main_admin:
        managed_clubs = Club.query.all()
    else:
        managed_clubs = Club.query.filter_by(president_id=current_user.id).all()

    form.club_id.choices = [(club.id, club.name) for club in managed_clubs]

    categories = Category.query.order_by(Category.name.asc()).all()
    form.category_id.choices = [(c.id, c.name) for c in categories]

    if form.validate_on_submit():
        # Etkinlik bilgilerini günceller ve değişiklikleri veritabanına kaydeder
        event.title = form.title.data
        event.description = sanitize_html(form.description.data)
        parsed_date = _parse_dt(form.date.data)
        opens_at = _parse_dt(form.registration_opens_at.data)
        closes_at = _parse_dt(form.registration_closes_at.data)
        if not parsed_date:
            flash("Provide a valid event date/time.", "danger")
            return render_template("event/edit_event.html", form=form, event=event)
        if opens_at and closes_at and opens_at > closes_at:
            flash("Registration open time must be before the close time.", "danger")
            return render_template("event/edit_event.html", form=form, event=event)
        if closes_at and closes_at > parsed_date:
            flash("Registration close time must be on/before the event time.", "danger")
            return render_template("event/edit_event.html", form=form, event=event)
        event.date = parsed_date
        event.location = form.location.data
        event.capacity = form.capacity.data
        event.club_id = form.club_id.data
        event.category_id = form.category_id.data
        event.registration_opens_at = opens_at
        event.registration_reminder_sent = False if closes_at != event.registration_closes_at else event.registration_reminder_sent
        event.registration_closes_at = closes_at
        db.session.commit()
        # Notify attendees about the update
        affected = EventAttendance.query.filter(
            EventAttendance.event_id == event.id,
            EventAttendance.status.in_(["confirmed", "waiting"]),
        ).all()
        for attendee in affected:
            send_notification(
                user_id=attendee.user_id,
                message=f"Event updated: {event.title}",
                notification_type="info",
                pref_field="receive_event_notifications",
            )
        flash("Event updated successfully!", "success")
        return redirect(url_for("event.event_detail", event_id=event.id))

    if event.date:
        form.date.data = event.date.strftime("%Y-%m-%dT%H:%M")
    form.club_id.data = event.club_id
    if event.category_id:
        form.category_id.data = event.category_id

    # Etkinlik düzenleme formunu event/edit_event.html şablonuna gönderir
    return render_template("event/edit_event.html", form=form, event=event)


# Etkinliği siler
@event_bp.route("/<int:event_id>/delete", methods=["POST"])
@login_required
def delete_event(event_id):
    # Belirtilen ID'ye sahip etkinliği veritabanından sorgular, yoksa 404 hatası döner
    event = Event.query.get_or_404(event_id)
    if not can_edit_or_delete_event(event):
        abort(403)
    try:
        # Etkinliği veritabanından siler
        db.session.delete(event)
        db.session.commit()
        log_audit_event(user=current_user, action="event_deleted", target_type="event", target_id=event_id, details=event.title)
        flash("Event deleted successfully!", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error deleting event: {str(e)}", "danger")

    return redirect(url_for("event.event_list"))


# Etkinlik katılımcısını kaldırır
@event_bp.route("/<int:event_id>/attendee/<int:user_id>/remove", methods=["POST"])
@login_required
@admin_or_manager_required
def remove_attendee(event_id, user_id):
    # Belirtilen ID'ye sahip etkinliği veritabanından sorgular, yoksa 404 hatası döner
    event = Event.query.get_or_404(event_id)
    if not can_edit_or_delete_event(event):
        abort(403)
    # Belirtilen kullanıcıya ait katılımı sorgular, yoksa 404 hatası döner
    attendance = EventAttendance.query.filter_by(event_id=event_id, user_id=user_id).first_or_404()
    # Katılımı veritabanından siler ve değişiklikleri kaydeder
    db.session.delete(attendance)
    db.session.commit()
    log_audit_event(user=current_user, action="attendee_removed", target_type="event", target_id=event_id, details=f"user {user_id}")
    send_notification(
        user_id=user_id,
        message=f"Your registration for '{event.title}' was removed.",
        notification_type="warning",
        pref_field="receive_event_notifications",
    )
    flash("Attendee has been removed.", "success")
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if wants_json:
        return jsonify({"status": "success", "message": "Attendee removed", "user_id": user_id, "event_id": event_id})
    return redirect(url_for("event.manage_attendees", event_id=event_id))


# Etkinlik katılımcısını onaylar
@event_bp.route("/<int:event_id>/attendee/<int:user_id>/confirm", methods=["POST"])
@login_required
@admin_or_manager_required
def confirm_attendee(event_id, user_id):
    # Belirtilen ID'ye sahip etkinliği veritabanından sorgular, yoksa 404 hatası döner
    event = Event.query.get_or_404(event_id)
    if not can_edit_or_delete_event(event):
        abort(403)
    # Belirtilen kullanıcıya ait katılımı sorgular, yoksa 404 hatası döner
    attendance = EventAttendance.query.filter_by(event_id=event_id, user_id=user_id).first_or_404()

    # Onaylanmış katılımcı sayısını kontrol eder
    confirmed_count = EventAttendance.query.filter_by(event_id=event_id, status="confirmed").count()

    if confirmed_count >= event.capacity:
        flash("Event is at full capacity.", "warning")
        return redirect(url_for("event.manage_attendees", event_id=event_id))

    # Katılım durumunu onaylanmış olarak günceller
    attendance.status = "confirmed"
    if not attendance.check_in_code:
        attendance.check_in_code = secrets.token_urlsafe(16)
    db.session.commit()

    # Kullanıcıya bildirim gönderir
    message = f"You have been confirmed for the event '{event.title}'."
    send_notification(user_id=user_id, message=message, notification_type="success", pref_field="receive_event_notifications")
    log_audit_event(user=current_user, action="attendee_confirmed", target_type="event", target_id=event_id, details=f"user {user_id}")

    flash("Attendee has been confirmed.", "success")
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"] or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if wants_json:
        return jsonify({"status": "success", "message": "Attendee confirmed", "user_id": user_id, "event_id": event_id})
    return redirect(url_for("event.manage_attendees", event_id=event_id))
