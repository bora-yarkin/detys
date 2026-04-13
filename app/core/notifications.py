# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

from datetime import datetime, timedelta
from typing import Optional
from app.core.extensions import db, mail
from app.models import Notification, User
from flask import url_for
from flask_mail import Message
from flask import current_app
from app.core.realtime import push_event


def send_notification(user_id, message, notification_type="info", pref_field: Optional[str] = None):
    user = User.query.get(user_id)
    if not user:
        return None
    if pref_field and hasattr(user, pref_field):
        if not getattr(user, pref_field, True):
            return None
    notification = Notification(user_id=user_id, message=message, notification_type=notification_type)
    db.session.add(notification)
    db.session.commit()
    unread_count = Notification.query.filter_by(user_id=user_id, is_read=False).count()
    push_event(
        user_id,
        {
            "type": "notification",
            "payload": {
                "id": notification.id,
                "message": notification.message,
                "created_at": notification.created_at.isoformat() if notification.created_at else "",
                "type": notification.notification_type,
                "unread_count": unread_count,
            },
        },
    )

def send_event_reminder_notification(event, user_id):
    """Etkinlikten bir saat önce hatırlatma bildirimi gönderir"""
    event_time = getattr(event, "date", None) or getattr(event, "start_time", None)
    if not event_time:
        return None
    current_time = datetime.now()
    time_difference = event_time - current_time

    # Etkinliğe bir saat veya daha az kaldıysa bildirim gönder
    if timedelta(hours=0) <= time_difference <= timedelta(hours=1):
        message = f"'{event.title}' etkinliği bir saat içinde başlayacak!"
        send_notification(user_id, message, notification_type="reminder", pref_field="receive_event_notifications")
