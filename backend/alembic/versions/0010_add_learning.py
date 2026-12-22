"""Add courses, quizzes, exercises, market scenarios and challenges.

The content delivered with the platform is in 0010_content.json.

Revision ID: 0010
Revises: 0009
"""

import json
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "challenges",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("ends_at > starts_at", name=op.f("ck_challenges_dates")),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_challenges_created_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_challenges")),
    )
    op.create_table(
        "courses",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=False),
        sa.Column("topic", sa.String(length=20), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("level IN ('beginner', 'professional')", name=op.f("ck_courses_level")),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_courses_created_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses")),
    )
    op.create_table(
        "market_scenarios",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("weeks", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("pattern", sa.String(length=10), nullable=True),
        sa.Column("is_published", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(kind = 'simulated') = (weeks IS NOT NULL)", name=op.f("ck_market_scenarios_weeks")
        ),
        sa.CheckConstraint(
            "kind IN ('simulated', 'historical')", name=op.f("ck_market_scenarios_kind")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_market_scenarios_created_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_scenarios")),
    )
    op.create_table(
        "challenge_participants",
        sa.Column("challenge_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("portfolio_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("final_return", sa.Float(), nullable=True),
        sa.Column("final_rank", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["challenge_id"],
            ["challenges.id"],
            name=op.f("fk_challenge_participants_challenge_id_challenges"),
        ),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolios.id"],
            name=op.f("fk_challenge_participants_portfolio_id_portfolios"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_challenge_participants_user_id_users")
        ),
        sa.PrimaryKeyConstraint("challenge_id", "user_id", name=op.f("pk_challenge_participants")),
        sa.UniqueConstraint("portfolio_id", name=op.f("uq_challenge_participants_portfolio_id")),
    )
    op.create_table(
        "exercises",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("course_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("rules", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"], name=op.f("fk_exercises_course_id_courses")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exercises")),
        sa.UniqueConstraint("course_id", name=op.f("uq_exercises_course_id")),
    )
    op.create_table(
        "lessons",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("course_id", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("widget", sa.String(length=20), nullable=True),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"], name=op.f("fk_lessons_course_id_courses")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lessons")),
    )
    op.create_index(op.f("ix_lessons_course_id"), "lessons", ["course_id"], unique=False)
    op.create_table(
        "quiz_attempts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("course_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("answers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"], name=op.f("fk_quiz_attempts_course_id_courses")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_quiz_attempts_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quiz_attempts")),
    )
    op.create_index(
        "ix_quiz_attempts_user_id_course_id",
        "quiz_attempts",
        ["user_id", "course_id"],
        unique=False,
    )
    op.create_table(
        "quiz_questions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("course_id", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("correct_option", sa.SmallInteger(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"], name=op.f("fk_quiz_questions_course_id_courses")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quiz_questions")),
    )
    op.create_index(
        op.f("ix_quiz_questions_course_id"), "quiz_questions", ["course_id"], unique=False
    )
    op.create_table(
        "scenario_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("scenario_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("weeks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("splits", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "initial_cash", sa.Numeric(precision=18, scale=2, asdecimal=False), nullable=False
        ),
        sa.Column("cost_rate", sa.Numeric(precision=9, scale=8, asdecimal=False), nullable=False),
        sa.Column("first_day", sa.Date(), nullable=True),
        sa.Column("last_day", sa.Date(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["scenario_id"],
            ["market_scenarios.id"],
            name=op.f("fk_scenario_runs_scenario_id_market_scenarios"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_scenario_runs_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_runs")),
    )
    op.create_index(
        "ix_scenario_runs_user_id_scenario_id",
        "scenario_runs",
        ["user_id", "scenario_id"],
        unique=False,
    )
    op.create_table(
        "exercise_attempts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("exercise_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("portfolio_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('open', 'passed', 'abandoned')", name=op.f("ck_exercise_attempts_status")
        ),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercises.id"],
            name=op.f("fk_exercise_attempts_exercise_id_exercises"),
        ),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolios.id"],
            name=op.f("fk_exercise_attempts_portfolio_id_portfolios"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_exercise_attempts_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exercise_attempts")),
        sa.UniqueConstraint("portfolio_id", name=op.f("uq_exercise_attempts_portfolio_id")),
    )
    op.create_index(
        "uq_exercise_attempts_open",
        "exercise_attempts",
        ["user_id", "exercise_id"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
    )
    op.create_table(
        "lesson_progress",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("lesson_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["lessons.id"],
            name=op.f("fk_lesson_progress_lesson_id_lessons"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_lesson_progress_user_id_users")
        ),
        sa.PrimaryKeyConstraint("user_id", "lesson_id", name=op.f("pk_lesson_progress")),
    )

    connection = op.get_bind()
    path = Path(__file__).with_name("0010_content.json")
    content = json.loads(path.read_text(encoding="utf-8"))
    tables = sa.MetaData()
    tables.reflect(
        connection,
        only=["courses", "lessons", "quiz_questions", "exercises", "market_scenarios"],
        resolve_fks=False,
    )
    for item in content["courses"]:
        parts = {name: item.pop(name) for name in ("lessons", "questions", "exercise")}
        courses = tables.tables["courses"]
        course_id = connection.scalar(
            sa.insert(courses).values(**item, is_published=True).returning(courses.c.id)
        )
        for name, rows in (("lessons", parts["lessons"]), ("quiz_questions", parts["questions"])):
            for position, row in enumerate(rows):
                connection.execute(
                    sa.insert(tables.tables[name]).values(
                        **row, course_id=course_id, position=position
                    )
                )
        if parts["exercise"]:
            connection.execute(
                sa.insert(tables.tables["exercises"]).values(
                    **parts["exercise"], course_id=course_id
                )
            )
    for item in content["scenarios"]:
        weeks = sa.null() if item["weeks"] is None else item["weeks"]
        connection.execute(
            sa.insert(tables.tables["market_scenarios"]).values(
                **{**item, "weeks": weeks}, is_published=True
            )
        )
    op.execute("""
        INSERT INTO challenges (title, description, starts_at, ends_at) VALUES (
            'First steps',
            'Everybody starts with the same virtual money. The best return wins.',
            now(), now() + interval '14 days'
        )
    """)

    op.execute("""
        INSERT INTO permissions (code, description) VALUES
        ('learning.use', 'Follow courses, play market scenarios and join challenges'),
        ('learning.manage', 'Write courses and market scenarios, and organise challenges')
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE (r.name IN ('administrator', 'user') AND p.code = 'learning.use')
           OR (r.name = 'administrator' AND p.code = 'learning.manage')
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions USING permissions
        WHERE permission_id = permissions.id AND code IN ('learning.use', 'learning.manage')
    """)
    op.execute("DELETE FROM permissions WHERE code IN ('learning.use', 'learning.manage')")
    op.drop_table("lesson_progress")
    op.drop_index(
        "uq_exercise_attempts_open",
        table_name="exercise_attempts",
        postgresql_where=sa.text("status = 'open'"),
    )
    op.drop_table("exercise_attempts")
    op.drop_index("ix_scenario_runs_user_id_scenario_id", table_name="scenario_runs")
    op.drop_table("scenario_runs")
    op.drop_index(op.f("ix_quiz_questions_course_id"), table_name="quiz_questions")
    op.drop_table("quiz_questions")
    op.drop_index("ix_quiz_attempts_user_id_course_id", table_name="quiz_attempts")
    op.drop_table("quiz_attempts")
    op.drop_index(op.f("ix_lessons_course_id"), table_name="lessons")
    op.drop_table("lessons")
    op.drop_table("exercises")
    op.drop_table("challenge_participants")
    op.drop_table("market_scenarios")
    op.drop_table("courses")
    op.drop_table("challenges")
