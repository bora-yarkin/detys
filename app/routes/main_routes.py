# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import os
import json
from datetime import datetime, timedelta
from flask import Blueprint, render_template, redirect, url_for, flash, abort, jsonify, request, Response, stream_with_context
from flask_login import login_required, current_user
from flask_wtf.csrf import CSRFError
from sqlalchemy import case
from app.models import Club, Event, EventAttendance, EventResource, Membership, Poll, Post, ContactMessage, User, Notification, ClubMessage, EventFeedback
from app.forms import ContactForm, MarkAsReadForm, MarkAllNotificationsReadForm
from app.core.extensions import db
from app.core.notifications import send_notification
from app.core.realtime import stream_events, push_event

main_bp = Blueprint("main", __name__)


# Ana sayfa
@main_bp.route("/")
def index():
    # En son gönderilen 4 gönderiyi sorgular
    posts = Post.query.order_by(Post.posted_at.desc()).limit(4).all()
    # Tüm kulüpleri isimlerine göre sıralayarak sorgular
    all_clubs = Club.query.filter_by(is_approved=True).order_by(Club.name).all()
    # Tüm etkinlikleri tarihine göre sıralayarak sorgular
    all_events = Event.query.join(Club).filter(Club.is_approved == True).order_by(Event.date.asc()).all()
    # Ana sayfa şablonuna gönderiler, kulüpler ve etkinlikleri gönderir
    return render_template("main/index.html", posts=posts, clubs=all_clubs, events=all_events)


# Kullanıcı dashboard'u
@main_bp.route("/dashboard")
@login_required
def dashboard():
    user = current_user

    if user.is_main_admin:
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        # Ana yönetici için toplam kullanıcı, kulüp ve etkinlik sayısını sorgular
        total_users = User.query.count()
        approved_clubs_q = Club.query.filter_by(is_approved=True)
        total_clubs = approved_clubs_q.count()
        total_events = Event.query.join(Club).filter(Club.is_approved == True).count()
        pending_clubs = Club.query.filter_by(is_approved=False).all()
        new_users_last_30 = User.query.filter(User.created_at >= thirty_days_ago).count()
        role_breakdown = dict(db.session.query(User.role, db.func.count(User.id)).group_by(User.role).all())

        # En popüler 5 etkinliği sorgular
        top_events = (
            db.session.query(Event.title, db.func.count(EventAttendance.user_id))
            .join(EventAttendance, Event.id == EventAttendance.event_id)
            .join(Club, Event.club_id == Club.id)
            .filter(EventAttendance.status == "confirmed", Club.is_approved == True)
            .group_by(Event.id)
            .order_by(db.func.count(EventAttendance.user_id).desc())
            .limit(5)
            .all()
        )

        # Tüm etkinlik kaynaklarını ve anketleri sorgular
        resource_count = (
            db.session.query(EventResource)
            .join(Event, EventResource.event_id == Event.id)
            .join(Club, Event.club_id == Club.id)
            .filter(Club.is_approved == True)
            .count()
        )
        poll_count = (
            db.session.query(Poll)
            .join(Event, Poll.event_id == Event.id)
            .join(Club, Event.club_id == Club.id)
            .filter(Club.is_approved == True)
            .count()
        )
        pending_memberships = (
            Membership.query.join(Club, Club.id == Membership.club_id)
            .filter(Membership.is_approved == False)
            .order_by(Membership.joined_at.desc())
            .limit(6)
            .all()
        )
        pending_membership_count = Membership.query.filter_by(is_approved=False).count()
        upcoming_events_admin = (
            Event.query.join(Club)
            .filter(Club.is_approved == True, Event.date >= db.func.now())
            .order_by(Event.date.asc())
            .limit(5)
            .all()
        )
        recent_contacts = ContactMessage.query.order_by(ContactMessage.submitted_at.desc()).limit(4).all()
        average_rating = db.session.query(db.func.avg(EventFeedback.rating)).scalar() or 0
        feedback_count = EventFeedback.query.count()

        dashboard_context = {
            "dashboard_mode": "admin",
            "total_users": total_users,
            "total_clubs": total_clubs,
            "total_events": total_events,
            "top_events": top_events,
            "resource_count": resource_count,
            "poll_count": poll_count,
            "pending_clubs": pending_clubs,
            "new_users_last_30": new_users_last_30,
            "role_breakdown": role_breakdown,
            "pending_memberships": pending_memberships,
            "pending_membership_count": pending_membership_count,
            "upcoming_events_admin": upcoming_events_admin,
            "recent_contacts": recent_contacts,
            "average_rating": average_rating,
            "feedback_count": feedback_count,
        }

    elif user.is_club_manager:
        # Kulüp yöneticisi için yönettiği kulüpleri sorgular
        clubs_managed = Club.query.filter_by(president_id=user.id).all()
        club_ids = [club.id for club in clubs_managed]

        # Bekleyen üyelik isteklerini ve yaklaşan etkinlikleri sorgular
        pending_membership_requests = Membership.query.filter(Membership.club_id.in_(club_ids), Membership.is_approved == False).count()
        upcoming_events = Event.query.filter(Event.club_id.in_(club_ids), Event.date >= db.func.now()).order_by(Event.date.asc()).limit(5).all()
        pending_memberships = (
            Membership.query.filter(Membership.club_id.in_(club_ids), Membership.is_approved == False)
            .order_by(Membership.joined_at.desc())
            .limit(6)
            .all()
        )
        approved_member_count = (
            Membership.query.filter(Membership.club_id.in_(club_ids), Membership.is_approved == True).count() if club_ids else 0
        )
        total_events_managed = Event.query.filter(Event.club_id.in_(club_ids)).count() if club_ids else 0

        # En popüler 5 etkinliği sorgular
        manager_top_events = (
            db.session.query(Event.title, db.func.count(EventAttendance.user_id))
            .join(EventAttendance, Event.id == EventAttendance.event_id)
            .filter(Event.club_id.in_(club_ids), EventAttendance.status == "confirmed")
            .group_by(Event.id)
            .order_by(db.func.count(EventAttendance.user_id).desc())
            .limit(5)
            .all()
        )

        # Tüm etkinlik kaynaklarını ve anketleri sorgular
        resource_count = db.session.query(EventResource).filter(EventResource.event_id.in_(db.session.query(Event.id).filter(Event.club_id.in_(club_ids)))).count()
        poll_count = db.session.query(Poll).filter(Poll.event_id.in_(db.session.query(Event.id).filter(Event.club_id.in_(club_ids)))).count()
        average_rating = (
            db.session.query(db.func.avg(EventFeedback.rating))
            .join(Event, EventFeedback.event_id == Event.id)
            .filter(Event.club_id.in_(club_ids))
            .scalar()
            or 0
        )
        feedback_count = (
            EventFeedback.query.join(Event, EventFeedback.event_id == Event.id)
            .filter(Event.club_id.in_(club_ids))
            .count()
            if club_ids
            else 0
        )

        attendance_summary = {}
        if upcoming_events:
            attendance_rows = (
                db.session.query(
                    EventAttendance.event_id,
                    db.func.sum(case((EventAttendance.status == "confirmed", 1), else_=0)).label("confirmed"),
                    db.func.sum(case((EventAttendance.status == "waiting", 1), else_=0)).label("waiting"),
                )
                .filter(EventAttendance.event_id.in_([ev.id for ev in upcoming_events]))
                .group_by(EventAttendance.event_id)
                .all()
            )
            attendance_summary = {
                row.event_id: {"confirmed": row.confirmed or 0, "waiting": row.waiting or 0}
                for row in attendance_rows
            }

        dashboard_context = {
            "dashboard_mode": "manager",
            "clubs_managed": clubs_managed,
            "pending_membership_requests": pending_membership_requests,
            "upcoming_events": upcoming_events,
            "manager_top_events": manager_top_events,
            "resource_count": resource_count,
            "poll_count": poll_count,
            "pending_memberships": pending_memberships,
            "approved_member_count": approved_member_count,
            "total_events_managed": total_events_managed,
            "average_rating": average_rating,
            "feedback_count": feedback_count,
            "attendance_summary": attendance_summary,
            "reports_available": bool(club_ids),
        }

    else:
        # Öğrenci için katıldığı etkinlikleri ve üye olduğu kulüpleri sorgular
        user_events = EventAttendance.query.join(Event, EventAttendance.event_id == Event.id).filter(EventAttendance.user_id == user.id, EventAttendance.status.in_(["confirmed", "waiting"])).all()
        joined_clubs = Membership.query.join(Club, Membership.club_id == Club.id).filter(Membership.user_id == user.id, Membership.is_approved == True).all()

        # Yer imlerine eklenen etkinlikleri ve kulüpleri sorgular
        bookmark_events = [bm.event for bm in user.bookmarks if bm.event]
        bookmark_clubs = [bm.club for bm in user.bookmarks if bm.club]

        dashboard_context = {
            "dashboard_mode": "student",
            "user_events": user_events,
            "joined_clubs": joined_clubs,
            "bookmark_events": bookmark_events,
            "bookmark_clubs": bookmark_clubs,
        }

    # Dashboard şablonuna kullanıcı ve dashboard_context'i gönderir
    return render_template("main/dashboard.html", user=user, **dashboard_context)


# İletişim sayfası
@main_bp.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        # Yeni iletişim mesajı oluşturur ve veritabanına ekler
        message = ContactMessage(name=form.name.data, email=form.email.data, message=form.message.data)
        db.session.add(message)
        db.session.commit()
        admins = User.query.filter_by(is_main_admin=True).all()
        snippet = (form.message.data or "")[:120]
        for admin in admins:
            send_notification(user_id=admin.id, message=f"New contact from {form.name.data}: {snippet}", notification_type="info")
        flash("Your message has been sent!", "success")
        return redirect(url_for("main.contact"))
    # İletişim formunu contact.html şablonuna gönderir
    return render_template("main/contact.html", form=form)


# Bildirimler sayfası
@main_bp.route("/notifications")
@login_required
def notifications():
    # Okunmamış ve okunmuş bildirimleri sorgular
    unread = current_user.notifications.filter_by(is_read=False).order_by(Notification.created_at.desc()).all()
    read = current_user.notifications.filter_by(is_read=True).order_by(Notification.created_at.desc()).all()
    # Her bildirim için form oluşturur
    forms = {notification.id: MarkAsReadForm() for notification in unread}
    mark_all_form = MarkAllNotificationsReadForm()
    # Bildirimler şablonuna bildirimleri ve formları gönderir
    return render_template("main/notifications.html", unread=unread, read=read, forms=forms, mark_all_form=mark_all_form)


# Bildirimi okundu olarak işaretler
@main_bp.route("/notifications/mark_read/<int:notification_id>", methods=["POST"])
@login_required
def mark_notification_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    if notification.user_id != current_user.id:
        abort(403)

    form = MarkAsReadForm()
    if form.validate_on_submit():
        notification.mark_as_read()
        db.session.commit()
        unread_count = current_user.notifications.filter_by(is_read=False).count()
        push_event(
            current_user.id,
            {
                "type": "notification_read_state",
                "payload": {"id": notification_id, "unread_count": unread_count},
            },
        )
        if request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"]:
            return jsonify({"status": "success", "message": "Notification marked as read.", "id": notification_id})
        flash("Notification marked as read.", "success")
    else:
        if request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"]:
            return jsonify({"status": "danger", "message": "Invalid request."}), 400
        flash("Invalid request.", "danger")
    return redirect(url_for("main.notifications"))


# Tüm bildirimleri okundu olarak işaretler
@main_bp.route("/notifications/mark_all_read", methods=["POST"])
@login_required
def mark_all_notifications_read():
    unread_notifications = current_user.notifications.filter_by(is_read=False).all()
    for notification in unread_notifications:
        notification.mark_as_read()
    db.session.commit()
    push_event(current_user.id, {"type": "notification_read_state", "payload": {"id": "all", "unread_count": 0}})
    if request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"]:
        return jsonify({"status": "success", "message": "All notifications marked as read."})
    flash("All notifications marked as read.", "success")
    return redirect(url_for("main.notifications"))


@main_bp.route("/notifications/feed")
@login_required
def notifications_feed():
    wants_json = request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"]
    unread = current_user.notifications.filter_by(is_read=False).order_by(Notification.created_at.desc()).limit(12).all()
    read = current_user.notifications.filter_by(is_read=True).order_by(Notification.created_at.desc()).limit(12).all()
    # Missed club messages per membership
    club_counts = []
    memberships = Membership.query.filter_by(user_id=current_user.id, is_approved=True).all()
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
        if missed:
            club = Club.query.get(mem.club_id)
            club_counts.append({"club_id": mem.club_id, "club_name": club.name if club else "Club", "missed": missed})
    if wants_json:
        payload = {
            "unread_count": len(unread),
            "unread": [
                {
                    "id": n.id,
                    "message": n.message,
                    "created_at": n.created_at.isoformat() if n.created_at else "",
                    "type": n.notification_type,
                }
                for n in unread
            ],
            "read": [
                {
                    "id": n.id,
                    "message": n.message,
                    "created_at": n.created_at.isoformat() if n.created_at else "",
                    "type": n.notification_type,
                }
                for n in read
            ],
            "club_missed": club_counts,
        }
        return jsonify(payload)
    return redirect(url_for("main.notifications"))


@main_bp.route("/events/stream")
@login_required
def realtime_events():
    def event_stream():
        initial = {
            "type": "hello",
            "payload": {
                "unread_count": current_user.unread_notifications_count,
            },
        }
        yield f"data: {json.dumps(initial)}\n\n"
        yield from stream_events(current_user.id)

    headers = {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Content-Type": "text/event-stream",
    }
    return Response(stream_with_context(event_stream()), headers=headers)


@main_bp.route("/contact/feed")
@login_required
def contact_feed():
    if not current_user.is_main_admin:
        abort(403)
    messages = ContactMessage.query.order_by(ContactMessage.submitted_at.desc()).limit(200).all()
    payload = [
        {
            "id": m.id,
            "content": m.message,
            "user": m.name,
            "user_id": 0,
            "timestamp": m.submitted_at.isoformat() if m.submitted_at else "",
            "attachment": None,
            "attachment_name": m.email,
        }
        for m in messages
    ]
    # reverse to chronological ascending
    return jsonify({"messages": list(reversed(payload))})


# Hata sayfalarını işler
@main_bp.app_errorhandler(CSRFError)
@main_bp.app_errorhandler(400)
@main_bp.app_errorhandler(401)
@main_bp.app_errorhandler(403)
@main_bp.app_errorhandler(404)
@main_bp.app_errorhandler(405)
@main_bp.app_errorhandler(406)
@main_bp.app_errorhandler(409)
@main_bp.app_errorhandler(418)
@main_bp.app_errorhandler(423)
@main_bp.app_errorhandler(428)
@main_bp.app_errorhandler(431)
@main_bp.app_errorhandler(451)
@main_bp.app_errorhandler(429)
@main_bp.app_errorhandler(500)
@main_bp.app_errorhandler(502)
@main_bp.app_errorhandler(503)
def handle_errors(error):
    background_image = url_for("static", filename="images/error.jpg")
    if isinstance(error, CSRFError):
        error_code = " 400 Bad Request"
        message = "The CSRF token is missing or invalid."
    else:
        error_code = error.code if hasattr(error, "code") else 500
    error_messages = {
        400: "Bad Request.",
        401: "Unauthorized access.",
        403: "You do not have permission to access this resource.",
        404: "The page you are looking for does not exist.",
        405: "Method Not Allowed.",
        406: "Not Acceptable.",
        409: "Conflict occurred.",
        418: "I'm a teapot.",
        423: "Locked.",
        428: "Precondition Required.",
        431: "Request Header Fields Too Large.",
        451: "Unavailable For Legal Reasons.",
        429: "Too Many Requests. Please try again later.",
        500: "An unexpected error has occurred. Please try again later.",
        502: "Bad Gateway.",
        503: "Service Unavailable. Please try again later.",
    }
    message = error_messages.get(error_code, "An error has occurred.")
    return render_template("main/error.html", background_image=background_image, error_code=error_code, message=message), error_code
