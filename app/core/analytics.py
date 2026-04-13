# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

from datetime import datetime, timedelta
from sqlalchemy import func, distinct
from app.core.extensions import db
from app.models import Event, EventAttendance, EventFeedback, User, Club, Category, Membership


# Bu sınıf sistemdeki temel metrikleri hesaplamak için kullanılıyor
# Kullanıcı, etkinlik, kulüp ve geri bildirim istatistiklerini çıkartıyor
class Analytics:
    @staticmethod
    def _scoped_event_ids(allowed_event_ids=None, allowed_club_ids=None, from_date=None, to_date=None, category_ids=None):
        query = db.session.query(Event.id)
        if allowed_event_ids is not None:
            query = query.filter(Event.id.in_(allowed_event_ids))
        if allowed_club_ids is not None:
            query = query.filter(Event.club_id.in_(allowed_club_ids))
        if from_date:
            query = query.filter(Event.date >= from_date)
        if to_date:
            query = query.filter(Event.date <= to_date)
        if category_ids:
            query = query.filter(Event.category_id.in_(category_ids))
        return query.subquery()

    @staticmethod
    def get_event_stats(allowed_event_ids=None, allowed_club_ids=None, from_date=None, to_date=None, category_ids=None):
        scoped_event_ids = Analytics._scoped_event_ids(allowed_event_ids, allowed_club_ids, from_date, to_date, category_ids)

        # Etkinliklere katılım sayılarını bulmak için subquery
        attendance_subquery = (
            db.session.query(EventAttendance.event_id, func.count(EventAttendance.user_id).label("attendee_count"))
            .filter(EventAttendance.event_id.in_(scoped_event_ids))
            .group_by(EventAttendance.event_id)
            .subquery()
        )

        average_attendance = db.session.query(func.avg(attendance_subquery.c.attendee_count)).scalar() or 0

        capacity_utilization = (
            db.session.query(
                func.avg(
                    func.coalesce(attendance_subquery.c.attendee_count, 0)
                    / func.nullif(Event.capacity * 1.0, 0)
                )
            )
            .outerjoin(attendance_subquery, attendance_subquery.c.event_id == Event.id)
            .filter(Event.id.in_(scoped_event_ids))
            .scalar()
            or 0
        )

        event_by_category = (
            db.session.query(Category.name, func.count(Event.id))
            .join(Event)
            .filter(Event.id.in_(scoped_event_ids))
            .group_by(Category.name)
            .all()
        )

        return {
            "total_events": db.session.query(func.count(Event.id)).filter(Event.id.in_(scoped_event_ids)).scalar() or 0,
            "event_by_category": event_by_category,
            "average_attendance": float(average_attendance),
            "popular_days": (
                db.session.query(func.extract("dow", Event.date), func.count(Event.id))
                .filter(Event.id.in_(scoped_event_ids))
                .group_by(func.extract("dow", Event.date))
                .all()
            ),
            "capacity_utilization": float(capacity_utilization * 100),
        }

    @staticmethod
    def get_user_stats(allowed_event_ids=None, allowed_club_ids=None, from_date=None, to_date=None):
        thirty_days = datetime.utcnow() - timedelta(days=30)
        scoped_event_ids = Analytics._scoped_event_ids(allowed_event_ids, allowed_club_ids, from_date, to_date)
        global_scope = allowed_club_ids is None

        if global_scope:
            total_users_value = User.query.count()
            active_users_query = db.session.query(func.count(distinct(EventAttendance.user_id))).filter(
                EventAttendance.registered_at >= thirty_days
            )
            new_users_value = User.query.filter(User.created_at >= thirty_days).count()
            total_memberships_query = Membership.query
            events_per_user = (
                db.session.query(EventAttendance.user_id, func.count(EventAttendance.event_id).label("event_count"))
                .group_by(EventAttendance.user_id)
                .subquery()
            )
        else:
            member_scope_query = db.session.query(Membership.user_id.label("user_id")).filter(Membership.club_id.in_(allowed_club_ids))
            attendee_scope_query = (
                db.session.query(EventAttendance.user_id.label("user_id"))
                .filter(EventAttendance.event_id.in_(scoped_event_ids))
            )
            if from_date:
                attendee_scope_query = attendee_scope_query.filter(EventAttendance.registered_at >= from_date)
            if to_date:
                attendee_scope_query = attendee_scope_query.filter(EventAttendance.registered_at <= to_date)

            scoped_users = member_scope_query.union(attendee_scope_query).subquery()
            total_users_value = db.session.query(func.count(distinct(scoped_users.c.user_id))).scalar() or 0

            events_per_user = (
                db.session.query(EventAttendance.user_id, func.count(EventAttendance.event_id).label("event_count"))
                .filter(EventAttendance.event_id.in_(scoped_event_ids))
                .group_by(EventAttendance.user_id)
                .subquery()
            )

            new_users_query = User.query.filter(User.created_at >= thirty_days).join(Membership, Membership.user_id == User.id).filter(Membership.club_id.in_(allowed_club_ids))
            new_users_value = new_users_query.distinct().count()

            active_users_query = db.session.query(func.count(distinct(EventAttendance.user_id))).filter(
                EventAttendance.registered_at >= thirty_days,
                EventAttendance.event_id.in_(scoped_event_ids),
            )

            total_memberships_query = Membership.query.filter(Membership.club_id.in_(allowed_club_ids))

        avg_events = db.session.query(func.avg(events_per_user.c.event_count)).scalar() or 0

        return {
            "total_users": total_users_value,
            "active_users": active_users_query.scalar() or 0,
            "new_users": new_users_value,
            "average_events_per_user": float(avg_events),
            "total_memberships": total_memberships_query.count(),
        }

    @staticmethod
    def get_club_stats(allowed_event_ids=None, allowed_club_ids=None):
        club_query = Club.query
        if allowed_club_ids is not None:
            club_query = club_query.filter(Club.id.in_(allowed_club_ids))

        members_subquery = db.session.query(Membership.club_id, func.count(Membership.user_id).label("member_count"))
        if allowed_club_ids is not None:
            members_subquery = members_subquery.filter(Membership.club_id.in_(allowed_club_ids))
        members_subquery = members_subquery.group_by(Membership.club_id).subquery()

        average_members = db.session.query(func.avg(members_subquery.c.member_count)).scalar() or 0

        active_clubs_query = db.session.query(Club.name, func.count(Event.id).label("event_count")).join(Event)
        if allowed_club_ids is not None:
            active_clubs_query = active_clubs_query.filter(Club.id.in_(allowed_club_ids))
        if allowed_event_ids is not None:
            active_clubs_query = active_clubs_query.filter(Event.id.in_(allowed_event_ids))

        return {
            "total_clubs": club_query.count(),
            "avg_members": float(average_members),
            "most_active_clubs": active_clubs_query.group_by(Club.name).order_by(func.count(Event.id).desc()).limit(5).all(),
        }

    @staticmethod
    def get_feedback_stats(allowed_event_ids=None, allowed_club_ids=None, from_date=None, to_date=None, category_ids=None):
        scoped_event_ids = Analytics._scoped_event_ids(allowed_event_ids, allowed_club_ids, from_date, to_date, category_ids)

        feedback_query = EventFeedback.query.join(Event, EventFeedback.event_id == Event.id).filter(EventFeedback.event_id.in_(scoped_event_ids))

        feedback_count_subquery = (
            db.session.query(EventFeedback.event_id, func.count(EventFeedback.id).label("feedback_count"))
            .filter(EventFeedback.event_id.in_(scoped_event_ids))
            .group_by(EventFeedback.event_id)
            .subquery()
        )

        average_feedback_volume = db.session.query(func.avg(feedback_count_subquery.c.feedback_count)).scalar() or 0

        rating_distribution = (
            db.session.query(EventFeedback.rating, func.count(EventFeedback.event_id))
            .filter(EventFeedback.event_id.in_(scoped_event_ids))
            .group_by(EventFeedback.rating)
            .all()
        )

        top_rated_events_query = db.session.query(Event.title, func.avg(EventFeedback.rating).label("avg_rating")).join(EventFeedback)
        top_rated_events_query = top_rated_events_query.filter(Event.id.in_(scoped_event_ids))

        return {
            "avg_rating": feedback_query.with_entities(func.avg(EventFeedback.rating)).scalar() or 0,
            "rating_distribution": rating_distribution,
            "top_rated_events": top_rated_events_query.group_by(Event.title).order_by(func.avg(EventFeedback.rating).desc()).limit(5).all(),
            "average_feedback_volume": float(average_feedback_volume),
        }
