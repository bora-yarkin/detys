# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import os
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from faker import Faker
from sqlalchemy import MetaData, inspect, select

from app import create_app
from app.models import (
    AuditLog,
    Bookmark,
    Category,
    Club,
    ClubMessage,
    ContactMessage,
    Event,
    EventAttendance,
    EventFeedback,
    EventResource,
    Membership,
    Notification,
    Poll,
    PollChoice,
    Post,
    User,
    db,
)


base_path = Path(__file__).resolve().parent
load_dotenv(base_path / ".env")
load_dotenv(base_path / "instance" / ".env")

db_url = os.environ.get("DATABASE_URL")
if not db_url:
    raise RuntimeError("Set DATABASE_URL in your .env (including password) before running this script.")
os.environ["DATABASE_URL"] = db_url


fake = Faker()
app = create_app()


def utc_now():
    # Keep values naive because the current schema uses TIMESTAMP WITHOUT TIME ZONE.
    return datetime.now(UTC).replace(tzinfo=None)


def notification_preferences(randomize=False):
    if not randomize:
        return {
            "receive_event_notifications": True,
            "receive_membership_notifications": True,
            "receive_feedback_notifications": True,
        }
    return {
        "receive_event_notifications": random.choice([True, False]),
        "receive_membership_notifications": random.choice([True, False]),
        "receive_feedback_notifications": random.choice([True, False]),
    }


def registration_window(event_date):
    opens_at = event_date - timedelta(days=random.randint(7, 45))
    closes_at = event_date - timedelta(days=random.randint(1, 5))
    if closes_at <= opens_at:
        closes_at = opens_at + timedelta(days=random.randint(2, 6))
        if closes_at >= event_date:
            closes_at = event_date - timedelta(days=1)
    return opens_at, closes_at


def reset_database():
    inspector = inspect(db.engine)
    table_names = inspector.get_table_names()

    if not table_names:
        db.create_all()
        print("No existing tables found. Created fresh schema.")
        return

    reflected_metadata = MetaData()
    reflected_metadata.reflect(bind=db.engine)

    has_data = False
    with db.engine.connect() as connection:
        for table in reflected_metadata.sorted_tables:
            if connection.execute(select(1).select_from(table).limit(1)).first() is not None:
                has_data = True
                break

    if has_data:
        print("Existing data detected. Dropping all tables before reseeding.")
    else:
        print("Existing tables detected. Recreating schema before reseeding.")

    db.session.remove()
    reflected_metadata.drop_all(bind=db.engine)
    db.create_all()


def seed_users():
    users = []
    admin = User(
        username="admin",
        email="admin@admin.com",
        role="main_admin",
        **notification_preferences(),
    )
    admin.set_password("password")
    users.append(admin)

    base_manager = User(
        username="manager",
        email="manager@manager.com",
        role="club_manager",
        **notification_preferences(),
    )
    base_manager.set_password("password")
    users.append(base_manager)

    base_student = User(
        username="student",
        email="student@student.com",
        role="student",
        **notification_preferences(),
    )
    base_student.set_password("password")
    users.append(base_student)

    for i in range(12):
        mgr = User(
            username=f"manager{i+1}",
            email=f"manager{i+1}@example.com",
            role="club_manager",
            **notification_preferences(randomize=True),
        )
        mgr.set_password("password")
        users.append(mgr)

    for i in range(80):
        student = User(
            username=fake.user_name() + str(i),
            email=fake.unique.email(),
            role="student",
            **notification_preferences(randomize=True),
        )
        student.set_password("password")
        users.append(student)

    db.session.add_all(users)
    db.session.commit()
    reserved_ids = {admin.id, base_manager.id, base_student.id}
    print(
        f"Added {len(users)} users "
        "(admin: admin@admin.com/password, manager: manager@manager.com/password, "
        "student: student@student.com/password)."
    )
    return reserved_ids


def seed_categories(n=24):
    categories = []
    for _ in range(n):
        categories.append(
            Category(name=fake.unique.word().capitalize(), created_at=fake.date_time_between(start_date="-2y", end_date="now"))
        )
    db.session.add_all(categories)
    db.session.commit()
    print(f"Added {n} categories.")


def seed_clubs(n=48, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    managers = [u for u in User.query.filter_by(role="club_manager").all() if u.id not in reserved_ids]
    clubs = []
    for _ in range(n):
        president = random.choice(managers)
        approved = random.choice([True, True, True, False])  # most approved
        club = Club(
            name=fake.unique.company(),
            description=fake.paragraph(nb_sentences=3),
            president_id=president.id,
            contact_email=fake.company_email(),
            is_approved=approved,
        )
        clubs.append(club)
    db.session.add_all(clubs)
    db.session.flush()

    # president auto-membership
    for club in clubs:
        db.session.merge(
            Membership(
                user_id=club.president_id,
                club_id=club.id,
                is_approved=True,
                joined_at=utc_now() - timedelta(days=random.randint(10, 200)),
                last_read_message_at=utc_now(),
            )
        )
    db.session.commit()
    print(f"Added {len(clubs)} clubs.")


def seed_memberships(n=480, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    users = [u for u in User.query.filter(User.role != "main_admin").all() if u.id not in reserved_ids]
    clubs = Club.query.filter_by(is_approved=True).all()
    existing = set((m.user_id, m.club_id) for m in Membership.query.all())
    added = 0
    attempts = 0
    while added < n and attempts < n * 3 and clubs:
        user = random.choice(users)
        club = random.choice(clubs)
        key = (user.id, club.id)
        attempts += 1
        if key in existing:
            continue
        existing.add(key)
        db.session.add(
            Membership(
                user_id=user.id,
                club_id=club.id,
                is_approved=random.choice([True, True, False]),
                joined_at=fake.date_time_between(start_date="-1y", end_date="now"),
                last_read_message_at=utc_now(),
            )
        )
        added += 1
    db.session.commit()
    print(f"Added {added} memberships.")


def seed_events(n=140):
    clubs = Club.query.filter_by(is_approved=True).all()
    categories = Category.query.all()
    events = []
    for _ in range(n):
        club = random.choice(clubs)
        event_date = fake.date_time_between(start_date="-30d", end_date="+150d")
        registration_opens_at = None
        registration_closes_at = None
        reminder_sent = False
        if random.random() > 0.2:
            registration_opens_at, registration_closes_at = registration_window(event_date)
            reminder_sent = registration_closes_at < utc_now()
        events.append(
            Event(
                title=fake.sentence(nb_words=5),
                description=fake.paragraph(nb_sentences=4),
                date=event_date,
                location=fake.city(),
                capacity=random.randint(30, 250),
                club_id=club.id,
                category_id=random.choice(categories).id if categories else None,
                registration_opens_at=registration_opens_at,
                registration_closes_at=registration_closes_at,
                registration_reminder_sent=reminder_sent,
            )
        )
    db.session.add_all(events)
    db.session.commit()
    print(f"Added {len(events)} events.")


def seed_attendance(n=560, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    users = [u for u in User.query.all() if u.id not in reserved_ids]
    events = Event.query.all()
    added = 0
    existing = set()
    for _ in range(n * 2):
        if added >= n or not events:
            break
        user = random.choice(users)
        event = random.choice(events)
        key = (user.id, event.id)
        if key in existing:
            continue
        existing.add(key)
        confirmed_count = EventAttendance.query.filter_by(event_id=event.id, status="confirmed").count()
        status = "confirmed" if confirmed_count < event.capacity else "waiting"
        registration_start = event.registration_opens_at or (event.date - timedelta(days=60))
        registration_end = event.registration_closes_at or event.date
        if registration_start >= registration_end:
            registration_start = registration_end - timedelta(days=1)
        registered_at = fake.date_time_between(start_date=registration_start, end_date=registration_end)
        check_in_code = None
        check_in_at = None
        if status == "confirmed":
            check_in_code = fake.uuid4()
            if event.date < utc_now():
                check_in_at = event.date + timedelta(hours=random.randint(0, 4))
        db.session.add(
            EventAttendance(
                user_id=user.id,
                event_id=event.id,
                status=status,
                registered_at=registered_at,
                check_in_code=check_in_code,
                check_in_at=check_in_at,
            )
        )
        added += 1
    db.session.commit()
    print(f"Added {added} event attendances.")


def seed_feedback(n=360, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    users = [u for u in User.query.all() if u.id not in reserved_ids]
    events = Event.query.all()
    feedbacks = []
    for _ in range(n):
        feedbacks.append(
            EventFeedback(
                event_id=random.choice(events).id,
                user_id=random.choice(users).id,
                rating=random.randint(1, 5),
                comment=fake.text(max_nb_chars=220),
                submitted_at=fake.date_time_between(start_date="-1y", end_date="now"),
            )
        )
    db.session.add_all(feedbacks)
    db.session.commit()
    print(f"Added {len(feedbacks)} feedback rows.")


def seed_posts(n=80, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    users = [u for u in User.query.all() if u.id not in reserved_ids]
    posts = []
    for _ in range(n):
        posts.append(
            Post(
                title=fake.sentence(nb_words=6),
                content=fake.paragraph(nb_sentences=12),
                posted_at=fake.date_time_between(start_date="-1y", end_date="now"),
                author_id=random.choice(users).id,
            )
        )
    db.session.add_all(posts)
    db.session.commit()
    print(f"Added {len(posts)} posts.")


def seed_notifications(n=640, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    users = [u for u in User.query.all() if u.id not in reserved_ids]
    types = ["info", "warning", "success"]
    notes = []
    for _ in range(n):
        notes.append(
            Notification(
                user_id=random.choice(users).id,
                message=fake.sentence(nb_words=10),
                notification_type=random.choice(types),
                created_at=fake.date_time_between(start_date="-120d", end_date="now"),
                is_read=random.choice([True, False]),
            )
        )
    db.session.add_all(notes)
    db.session.commit()
    print(f"Added {len(notes)} notifications.")


def seed_event_resources(n=320):
    events = Event.query.all()
    resources = []
    for _ in range(n):
        filename = fake.file_name(extension="pdf")
        # Stored relative to instance event_resources folder
        filepath = f"event_resources/{filename}"
        resources.append(
            EventResource(
                event_id=random.choice(events).id,
                filename=filename,
                upload_date=fake.date_time_between(start_date="-1y", end_date="now"),
                filepath=filepath,
            )
        )
    db.session.add_all(resources)
    db.session.commit()
    print(f"Added {len(resources)} event resources.")


def seed_polls(n=100, choices_per_poll=16):
    events = Event.query.all()
    polls = []
    for _ in range(n):
        polls.append(
            Poll(
                event_id=random.choice(events).id,
                question=fake.sentence(nb_words=8),
                created_at=fake.date_time_between(start_date="-200d", end_date="now"),
            )
        )
    db.session.add_all(polls)
    db.session.flush()

    choices = []
    for poll in polls:
        for _ in range(choices_per_poll):
            choices.append(
                PollChoice(
                    poll_id=poll.id,
                    choice_text=fake.word(),
                    votes=random.randint(0, 100),
                )
            )
    db.session.add_all(choices)
    db.session.commit()
    print(f"Added {len(polls)} polls and {len(choices)} choices.")


def seed_bookmarks(n=200, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    users = [u for u in User.query.all() if u.id not in reserved_ids]
    events = Event.query.all()
    clubs = Club.query.all()
    marks = []
    for _ in range(n):
        marks.append(
            Bookmark(
                user_id=random.choice(users).id,
                event_id=random.choice(events).id if random.choice([True, False]) else None,
                club_id=random.choice(clubs).id if random.choice([True, False]) else None,
                created_at=fake.date_time_between(start_date="-120d", end_date="now"),
            )
        )
    db.session.add_all(marks)
    db.session.commit()
    print(f"Added {len(marks)} bookmarks.")


def seed_club_messages(n=560, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    clubs = Club.query.filter_by(is_approved=True).all()
    users = [u for u in User.query.all() if u.id not in reserved_ids]
    msgs = []
    for _ in range(n):
        attachment_path = None
        attachment_name = None
        if random.random() < 0.25:
            attachment_name = fake.file_name(extension=random.choice(["png", "jpg", "pdf", "docx"]))
            attachment_path = f"club_uploads/{attachment_name}"
        msgs.append(
            ClubMessage(
                club_id=random.choice(clubs).id,
                user_id=random.choice(users).id,
                content=fake.sentence(nb_words=14),
                timestamp=fake.date_time_between(start_date="-120d", end_date="now"),
                attachment_path=attachment_path,
                attachment_name=attachment_name,
            )
        )
    db.session.add_all(msgs)
    db.session.commit()
    print(f"Added {len(msgs)} club messages.")


def seed_contact_messages(n=60):
    msgs = []
    for _ in range(n):
        msgs.append(
            ContactMessage(
                name=fake.name(),
                email=fake.email(),
                message=fake.paragraph(nb_sentences=3),
                submitted_at=fake.date_time_between(start_date="-60d", end_date="now"),
            )
        )
    db.session.add_all(msgs)
    db.session.commit()
    print(f"Added {len(msgs)} contact messages.")


def seed_audit_logs(n=240, reserved_ids=None):
    reserved_ids = reserved_ids or set()
    users = [u for u in User.query.all() if u.id not in reserved_ids]
    events = Event.query.all()
    clubs = Club.query.all()
    messages = ClubMessage.query.all()
    posts = Post.query.all()
    actions = [
        "login",
        "logout",
        "create_event",
        "update_club",
        "post_message",
        "approve_membership",
        "bookmark_item",
    ]
    target_sources = {
        "event": events,
        "club": clubs,
        "user": users,
        "message": messages,
        "post": posts,
    }
    logs = []
    for _ in range(n):
        target_type = random.choice(list(target_sources.keys()))
        source = target_sources[target_type]
        target_id = random.choice(source).id if source else None
        user_id = random.choice(users).id if users else None
        logs.append(
            AuditLog(
                user_id=user_id,
                action=random.choice(actions),
                target_type=target_type,
                target_id=target_id,
                ip_address=fake.ipv4(),
                created_at=fake.date_time_between(start_date="-180d", end_date="now"),
                details=None if random.random() < 0.2 else fake.paragraph(nb_sentences=2),
            )
        )
    db.session.add_all(logs)
    db.session.commit()
    print(f"Added {len(logs)} audit logs.")


def main():
    reset_database()

    reserved = seed_users()
    seed_categories()
    seed_clubs(reserved_ids=reserved)
    seed_memberships(reserved_ids=reserved)
    seed_events()
    seed_attendance(reserved_ids=reserved)
    seed_feedback(reserved_ids=reserved)
    seed_posts(reserved_ids=reserved)
    seed_notifications(reserved_ids=reserved)
    seed_event_resources()
    seed_polls()
    seed_bookmarks(reserved_ids=reserved)
    seed_club_messages(reserved_ids=reserved)
    seed_contact_messages()
    seed_audit_logs(reserved_ids=reserved)
    print("Random data population completed.")


if __name__ == "__main__":
    with app.app_context():
        main()
