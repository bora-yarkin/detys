# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

from flask_apscheduler import APScheduler
from app.models import Event, EventAttendance, Membership
from datetime import datetime, timedelta
from sqlalchemy import or_
from app.core.notifications import send_notification
from app.core.extensions import db
from app.core.assets import ensure_frontend_assets

scheduler = APScheduler()

@scheduler.task('interval', id='check_upcoming_events', minutes=1)
def check_upcoming_events():
    """Her dakikada bir yaklaşan etkinlikleri kontrol eder"""
    with scheduler.app.app_context():
        now = datetime.now()
        upcoming_events = Event.query.filter(
            Event.date > now,
            Event.date <= now + timedelta(hours=1),
            Event.date >= now + timedelta(minutes=59)
        ).all()
        
        for event in upcoming_events:
            attendees = EventAttendance.query.filter_by(
                event_id=event.id,
                status="confirmed"
            ).all()
            
            for attendance in attendees:
                time_until = int((event.date - now).total_seconds() / 60)
                message = f"Reminder: Event '{event.title}' starts in {time_until} minutes!"
                send_notification(
                    user_id=attendance.user_id,
                    message=message,
                    notification_type="info",
                    pref_field="receive_event_notifications",
                )


@scheduler.task('interval', id='refresh_frontend_assets_weekly', days=7)
def refresh_frontend_assets_weekly():
    """Refresh cached vendor assets weekly."""
    with scheduler.app.app_context():
        ensure_frontend_assets(scheduler.app, force=True)


@scheduler.task('interval', id='registration_window_reminders', minutes=15)
def registration_window_reminders():
    """Remind club members before registration closes."""
    with scheduler.app.app_context():
        now = datetime.utcnow()
        soon = now + timedelta(hours=3)
        closing_events = (
            Event.query.filter(
                Event.registration_closes_at.isnot(None),
                Event.registration_closes_at >= now,
                Event.registration_closes_at <= soon,
                or_(Event.registration_reminder_sent.is_(False), Event.registration_reminder_sent.is_(None)),
            ).all()
        )
        for event in closing_events:
            member_ids = [
                m.user_id
                for m in Membership.query.filter_by(club_id=event.club_id, is_approved=True).all()
            ]
            if not member_ids:
                continue
            for uid in member_ids:
                already_registered = EventAttendance.query.filter_by(event_id=event.id, user_id=uid).first()
                if already_registered:
                    continue
                send_notification(
                    user_id=uid,
                    message=f"Registration closes soon for '{event.title}'. Reserve your spot.",
                    notification_type="warning",
                    pref_field="receive_event_notifications",
                )
            event.registration_reminder_sent = True
        db.session.commit()
