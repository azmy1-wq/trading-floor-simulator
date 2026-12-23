"""Add video lessons, learning streaks, reward points, the demo card and the assistant.

Quizzes that users have already passed give their points here. Nothing else of
the existing data changes.

Revision ID: 0013
Revises: 0012
"""

import json
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

CONTENT = Path(__file__).with_name("0013_content.json")


def _created_at(name: str = "created_at") -> sa.Column:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def _user(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["user_id"], ["users.id"], name=op.f(f"fk_{table}_user_id_users")
    )


def upgrade() -> None:
    lessons = op.create_table(
        "video_lessons",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("level", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("minutes", sa.SmallInteger(), nullable=False),
        sa.Column("video_url", sa.Text(), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=False),
        sa.Column("takeaways", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "level IN ('beginner', 'intermediate', 'advanced')", name=op.f("ck_video_lessons_level")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_video_lessons")),
        sa.UniqueConstraint("category", "position", name=op.f("uq_video_lessons_category")),
    )
    op.create_table(
        "video_progress",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("lesson_id", sa.BigInteger(), nullable=False),
        sa.Column("watched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("quiz_score", sa.Float(), nullable=True),
        sa.Column("passed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["video_lessons.id"],
            name=op.f("fk_video_progress_lesson_id_video_lessons"),
        ),
        _user("video_progress"),
        sa.PrimaryKeyConstraint("user_id", "lesson_id", name=op.f("pk_video_progress")),
    )
    op.create_table(
        "learning_days",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        _user("learning_days"),
        sa.PrimaryKeyConstraint("user_id", "day", name=op.f("pk_learning_days")),
    )
    op.create_table(
        "reward_points",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("label", sa.String(250), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        _created_at(),
        sa.CheckConstraint(
            "source IN ('video', 'video_quiz', 'course_quiz', 'streak')",
            name=op.f("ck_reward_points_source"),
        ),
        sa.CheckConstraint("points > 0", name=op.f("ck_reward_points_points")),
        _user("reward_points"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reward_points")),
        sa.UniqueConstraint(
            "user_id", "source", "source_id", name=op.f("uq_reward_points_user_id")
        ),
    )
    op.create_table(
        "reward_claims",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("status", sa.String(10), server_default="pending", nullable=False),
        _created_at(),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_by", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'paid', 'refused')", name=op.f("ck_reward_claims_status")
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"], ["users.id"], name=op.f("fk_reward_claims_decided_by_users")
        ),
        _user("reward_claims"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reward_claims")),
    )
    op.create_index(
        "uq_reward_claims_active",
        "reward_claims",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'refused'"),
    )
    op.create_table(
        "cards",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("is_frozen", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_contactless", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("monthly_limit", sa.Numeric(18, 2), nullable=False),
        _created_at(),
        _user("cards"),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_cards")),
    )
    op.create_table(
        "card_entries",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        _created_at(),
        sa.CheckConstraint("kind IN ('reward', 'purchase')", name=op.f("ck_card_entries_kind")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["cards.user_id"], name=op.f("fk_card_entries_user_id_cards")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_entries")),
    )
    op.create_index(op.f("ix_card_entries_user_id"), "card_entries", ["user_id"])
    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source", sa.String(10), nullable=True),
        # Set when the user clears the conversation: the daily limit still counts it.
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        _created_at(),
        sa.CheckConstraint(
            "role IN ('user', 'assistant')", name=op.f("ck_assistant_messages_role")
        ),
        _user("assistant_messages"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assistant_messages")),
    )
    op.create_index(op.f("ix_assistant_messages_user_id"), "assistant_messages", ["user_id"])

    positions: dict[str, int] = {}
    rows = []
    for item in json.loads(CONTENT.read_text(encoding="utf-8")):
        position = positions.get(item["category"], 0)
        positions[item["category"]] = position + 1
        rows.append({**item, "position": position, "is_published": True})
    op.bulk_insert(lessons, rows)
    op.execute("""
        INSERT INTO reward_points (user_id, source, source_id, label, points)
        SELECT DISTINCT a.user_id, 'course_quiz', a.course_id, 'Course quiz: ' || c.title, 50
        FROM quiz_attempts a JOIN courses c ON c.id = a.course_id WHERE a.passed
    """)


def downgrade() -> None:
    op.drop_index(op.f("ix_assistant_messages_user_id"), table_name="assistant_messages")
    op.drop_table("assistant_messages")
    op.drop_index(op.f("ix_card_entries_user_id"), table_name="card_entries")
    op.drop_table("card_entries")
    op.drop_table("cards")
    op.drop_index(
        "uq_reward_claims_active",
        table_name="reward_claims",
        postgresql_where=sa.text("status <> 'refused'"),
    )
    op.drop_table("reward_claims")
    op.drop_table("reward_points")
    op.drop_table("learning_days")
    op.drop_table("video_progress")
    op.drop_table("video_lessons")
