# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

from typing import Optional
from flask import request, has_request_context
from app.core.extensions import db
from app.models import AuditLog, User


def log_audit_event(user: Optional[User], action: str, target_type: Optional[str] = None, target_id: Optional[int] = None, details: Optional[str] = None):
    try:
        entry = AuditLog(
            user_id=user.id if user else None,
            action=action,
            target_type=target_type,
            target_id=target_id,
            ip_address=request.remote_addr if has_request_context() else None,
            details=details,
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
        # Do not break primary flows if audit logging fails.
        return None
    return entry
