# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

"""empty message

Revision ID: 7a09663daf2f
Revises: 0c0473944989
Create Date: 2025-12-03 09:58:26.989949

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7a09663daf2f'
down_revision = '0c0473944989'
branch_labels = None
depends_on = None


def upgrade():
    """Add ON DELETE CASCADE to foreign keys."""

    def recreate_table(table_name, columns, fk_constraints, pk_constraint=None):
        new_name = f"{table_name}_new"
        args = list(columns) + list(fk_constraints)
        if pk_constraint is not None:
            args.append(pk_constraint)

        op.create_table(new_name, *args)
        col_names = [col.name for col in columns]
        cols_csv = ", ".join(col_names)
        op.execute(f"INSERT INTO {new_name} ({cols_csv}) SELECT {cols_csv} FROM {table_name}")
        op.drop_table(table_name)
        op.rename_table(new_name, table_name)

    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"
    if is_sqlite:
        op.execute(sa.text("PRAGMA foreign_keys=OFF"))

        recreate_table(
            "bookmarks",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("event_id", sa.Integer(), nullable=True),
                sa.Column("club_id", sa.Integer(), nullable=True),
                sa.Column("created_at", sa.DateTime(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
                sa.ForeignKeyConstraint(["club_id"], ["clubs.id"], ondelete="CASCADE"),
                sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
            ],
        )

        recreate_table(
            "club_message",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("club_id", sa.Integer(), nullable=False),
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("content", sa.Text(), nullable=False),
                sa.Column("timestamp", sa.DateTime(), nullable=False),
                sa.Column("attachment_path", sa.String(length=255), nullable=True),
                sa.Column("attachment_name", sa.String(length=255), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["club_id"], ["clubs.id"], ondelete="CASCADE"),
                sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            ],
        )

        recreate_table(
            "event_attendance",
            [
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("event_id", sa.Integer(), nullable=False),
                sa.Column("status", sa.String(length=20), nullable=False),
                sa.Column("registered_at", sa.DateTime(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
                sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
                sa.PrimaryKeyConstraint("user_id", "event_id"),
            ],
        )

        recreate_table(
            "event_feedbacks",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("event_id", sa.Integer(), nullable=False),
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("rating", sa.Integer(), nullable=False),
                sa.Column("comment", sa.Text(), nullable=True),
                sa.Column("submitted_at", sa.DateTime(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
                sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
            ],
        )

        recreate_table(
            "event_resources",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("event_id", sa.Integer(), nullable=False),
                sa.Column("filename", sa.String(length=255), nullable=False),
                sa.Column("upload_date", sa.DateTime(), nullable=True),
                sa.Column("filepath", sa.String(length=255), nullable=False),
            ],
            [sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE")],
        )

        recreate_table(
            "poll_choices",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("poll_id", sa.Integer(), nullable=False),
                sa.Column("choice_text", sa.String(length=255), nullable=False),
                sa.Column("votes", sa.Integer(), nullable=True),
            ],
            [sa.ForeignKeyConstraint(["poll_id"], ["polls.id"], ondelete="CASCADE")],
        )

        recreate_table(
            "polls",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("event_id", sa.Integer(), nullable=False),
                sa.Column("question", sa.String(length=255), nullable=False),
                sa.Column("created_at", sa.DateTime(), nullable=True),
            ],
            [sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE")],
        )

        recreate_table(
            "events",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("title", sa.String(length=150), nullable=False),
                sa.Column("description", sa.Text(), nullable=True),
                sa.Column("date", sa.DateTime(), nullable=False),
                sa.Column("location", sa.String(length=150), nullable=False),
                sa.Column("capacity", sa.Integer(), nullable=False),
                sa.Column("club_id", sa.Integer(), nullable=False),
                sa.Column("category_id", sa.Integer(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["club_id"], ["clubs.id"], ondelete="CASCADE"),
                sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="CASCADE"),
            ],
        )

        recreate_table(
            "memberships",
            [
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("club_id", sa.Integer(), nullable=False),
                sa.Column("is_approved", sa.Boolean(), nullable=True),
                sa.Column("joined_at", sa.DateTime(), nullable=True),
                sa.Column("last_read_message_at", sa.DateTime(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["club_id"], ["clubs.id"], ondelete="CASCADE"),
                sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
                sa.PrimaryKeyConstraint("user_id", "club_id"),
            ],
        )

        recreate_table(
            "notifications",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("message", sa.String(length=255), nullable=False),
                sa.Column("notification_type", sa.String(length=50), nullable=False),
                sa.Column("created_at", sa.DateTime(), nullable=True),
                sa.Column("is_read", sa.Boolean(), nullable=True),
            ],
            [sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE")],
        )

        recreate_table(
            "posts",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("title", sa.String(length=150), nullable=False),
                sa.Column("content", sa.Text(), nullable=False),
                sa.Column("posted_at", sa.DateTime(), nullable=True),
                sa.Column("author_id", sa.Integer(), nullable=False),
            ],
            [sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="CASCADE")],
        )

        op.execute(sa.text("PRAGMA foreign_keys=ON"))
        return

    # Non-SQLite: adjust constraints in place
    fk_specs = [
        ("bookmarks", "bookmarks_user_id_fkey", "users", ["user_id"], ["id"]),
        ("bookmarks", "bookmarks_club_id_fkey", "clubs", ["club_id"], ["id"]),
        ("bookmarks", "bookmarks_event_id_fkey", "events", ["event_id"], ["id"]),
        ("club_message", "club_message_club_id_fkey", "clubs", ["club_id"], ["id"]),
        ("club_message", "club_message_user_id_fkey", "users", ["user_id"], ["id"]),
        ("event_attendance", "event_attendance_user_id_fkey", "users", ["user_id"], ["id"]),
        ("event_attendance", "event_attendance_event_id_fkey", "events", ["event_id"], ["id"]),
        ("event_feedbacks", "event_feedbacks_event_id_fkey", "events", ["event_id"], ["id"]),
        ("event_feedbacks", "event_feedbacks_user_id_fkey", "users", ["user_id"], ["id"]),
        ("event_resources", "event_resources_event_id_fkey", "events", ["event_id"], ["id"]),
        ("poll_choices", "poll_choices_poll_id_fkey", "polls", ["poll_id"], ["id"]),
        ("polls", "polls_event_id_fkey", "events", ["event_id"], ["id"]),
        ("events", "events_club_id_fkey", "clubs", ["club_id"], ["id"]),
        ("events", "events_category_id_fkey", "categories", ["category_id"], ["id"]),
        ("memberships", "memberships_club_id_fkey", "clubs", ["club_id"], ["id"]),
        ("memberships", "memberships_user_id_fkey", "users", ["user_id"], ["id"]),
        ("notifications", "notifications_user_id_fkey", "users", ["user_id"], ["id"]),
        ("posts", "posts_author_id_fkey", "users", ["author_id"], ["id"]),
    ]

    for table, constraint_name, ref_table, local_cols, remote_cols in fk_specs:
        op.drop_constraint(constraint_name, table, type_="foreignkey")
        op.create_foreign_key(
            constraint_name, table, ref_table, local_cols, remote_cols, ondelete="CASCADE"
        )


def downgrade():
    """Remove ON DELETE CASCADE from foreign keys."""

    def recreate_table(table_name, columns, fk_constraints, pk_constraint=None):
        new_name = f"{table_name}_new"
        args = list(columns) + list(fk_constraints)
        if pk_constraint is not None:
            args.append(pk_constraint)

        op.create_table(new_name, *args)
        col_names = [col.name for col in columns]
        cols_csv = ", ".join(col_names)
        op.execute(f"INSERT INTO {new_name} ({cols_csv}) SELECT {cols_csv} FROM {table_name}")
        op.drop_table(table_name)
        op.rename_table(new_name, table_name)

    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"
    if is_sqlite:
        op.execute(sa.text("PRAGMA foreign_keys=OFF"))

        recreate_table(
            "bookmarks",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("event_id", sa.Integer(), nullable=True),
                sa.Column("club_id", sa.Integer(), nullable=True),
                sa.Column("created_at", sa.DateTime(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["club_id"], ["clubs.id"]),
                sa.ForeignKeyConstraint(["event_id"], ["events.id"]),
                sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            ],
        )

        recreate_table(
            "club_message",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("club_id", sa.Integer(), nullable=False),
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("content", sa.Text(), nullable=False),
                sa.Column("timestamp", sa.DateTime(), nullable=False),
                sa.Column("attachment_path", sa.String(length=255), nullable=True),
                sa.Column("attachment_name", sa.String(length=255), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["club_id"], ["clubs.id"]),
                sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            ],
        )

        recreate_table(
            "event_attendance",
            [
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("event_id", sa.Integer(), nullable=False),
                sa.Column("status", sa.String(length=20), nullable=False),
                sa.Column("registered_at", sa.DateTime(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
                sa.ForeignKeyConstraint(["event_id"], ["events.id"]),
                sa.PrimaryKeyConstraint("user_id", "event_id"),
            ],
        )

        recreate_table(
            "event_feedbacks",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("event_id", sa.Integer(), nullable=False),
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("rating", sa.Integer(), nullable=False),
                sa.Column("comment", sa.Text(), nullable=True),
                sa.Column("submitted_at", sa.DateTime(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
                sa.ForeignKeyConstraint(["event_id"], ["events.id"]),
            ],
        )

        recreate_table(
            "event_resources",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("event_id", sa.Integer(), nullable=False),
                sa.Column("filename", sa.String(length=255), nullable=False),
                sa.Column("upload_date", sa.DateTime(), nullable=True),
                sa.Column("filepath", sa.String(length=255), nullable=False),
            ],
            [sa.ForeignKeyConstraint(["event_id"], ["events.id"])],
        )

        recreate_table(
            "poll_choices",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("poll_id", sa.Integer(), nullable=False),
                sa.Column("choice_text", sa.String(length=255), nullable=False),
                sa.Column("votes", sa.Integer(), nullable=True),
            ],
            [sa.ForeignKeyConstraint(["poll_id"], ["polls.id"])],
        )

        recreate_table(
            "polls",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("event_id", sa.Integer(), nullable=False),
                sa.Column("question", sa.String(length=255), nullable=False),
                sa.Column("created_at", sa.DateTime(), nullable=True),
            ],
            [sa.ForeignKeyConstraint(["event_id"], ["events.id"])],
        )

        recreate_table(
            "events",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("title", sa.String(length=150), nullable=False),
                sa.Column("description", sa.Text(), nullable=True),
                sa.Column("date", sa.DateTime(), nullable=False),
                sa.Column("location", sa.String(length=150), nullable=False),
                sa.Column("capacity", sa.Integer(), nullable=False),
                sa.Column("club_id", sa.Integer(), nullable=False),
                sa.Column("category_id", sa.Integer(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["club_id"], ["clubs.id"]),
                sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
            ],
        )

        recreate_table(
            "memberships",
            [
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("club_id", sa.Integer(), nullable=False),
                sa.Column("is_approved", sa.Boolean(), nullable=True),
                sa.Column("joined_at", sa.DateTime(), nullable=True),
                sa.Column("last_read_message_at", sa.DateTime(), nullable=True),
            ],
            [
                sa.ForeignKeyConstraint(["club_id"], ["clubs.id"]),
                sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
                sa.PrimaryKeyConstraint("user_id", "club_id"),
            ],
        )

        recreate_table(
            "notifications",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("user_id", sa.Integer(), nullable=False),
                sa.Column("message", sa.String(length=255), nullable=False),
                sa.Column("notification_type", sa.String(length=50), nullable=False),
                sa.Column("created_at", sa.DateTime(), nullable=True),
                sa.Column("is_read", sa.Boolean(), nullable=True),
            ],
            [sa.ForeignKeyConstraint(["user_id"], ["users.id"])],
        )

        recreate_table(
            "posts",
            [
                sa.Column("id", sa.Integer(), primary_key=True),
                sa.Column("title", sa.String(length=150), nullable=False),
                sa.Column("content", sa.Text(), nullable=False),
                sa.Column("posted_at", sa.DateTime(), nullable=True),
                sa.Column("author_id", sa.Integer(), nullable=False),
            ],
            [sa.ForeignKeyConstraint(["author_id"], ["users.id"])],
        )

        op.execute(sa.text("PRAGMA foreign_keys=ON"))
        return

    fk_specs = [
        ("bookmarks", "bookmarks_user_id_fkey", "users", ["user_id"], ["id"]),
        ("bookmarks", "bookmarks_club_id_fkey", "clubs", ["club_id"], ["id"]),
        ("bookmarks", "bookmarks_event_id_fkey", "events", ["event_id"], ["id"]),
        ("club_message", "club_message_club_id_fkey", "clubs", ["club_id"], ["id"]),
        ("club_message", "club_message_user_id_fkey", "users", ["user_id"], ["id"]),
        ("event_attendance", "event_attendance_user_id_fkey", "users", ["user_id"], ["id"]),
        ("event_attendance", "event_attendance_event_id_fkey", "events", ["event_id"], ["id"]),
        ("event_feedbacks", "event_feedbacks_event_id_fkey", "events", ["event_id"], ["id"]),
        ("event_feedbacks", "event_feedbacks_user_id_fkey", "users", ["user_id"], ["id"]),
        ("event_resources", "event_resources_event_id_fkey", "events", ["event_id"], ["id"]),
        ("poll_choices", "poll_choices_poll_id_fkey", "polls", ["poll_id"], ["id"]),
        ("polls", "polls_event_id_fkey", "events", ["event_id"], ["id"]),
        ("events", "events_club_id_fkey", "clubs", ["club_id"], ["id"]),
        ("events", "events_category_id_fkey", "categories", ["category_id"], ["id"]),
        ("memberships", "memberships_club_id_fkey", "clubs", ["club_id"], ["id"]),
        ("memberships", "memberships_user_id_fkey", "users", ["user_id"], ["id"]),
        ("notifications", "notifications_user_id_fkey", "users", ["user_id"], ["id"]),
        ("posts", "posts_author_id_fkey", "users", ["author_id"], ["id"]),
    ]

    for table, constraint_name, ref_table, local_cols, remote_cols in fk_specs:
        op.drop_constraint(constraint_name, table, type_="foreignkey")
        op.create_foreign_key(constraint_name, table, ref_table, local_cols, remote_cols)
