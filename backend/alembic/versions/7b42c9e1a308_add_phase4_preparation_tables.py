"""add phase 4 unified preparation and granular attempt tracking tables

Revision ID: 7b42c9e1a308
Revises: 2685ae4f59b6
Create Date: 2026-12-27 11:45:00.000000

Strictly additive migration:
- Adds `track_focus_topics` JSONB column to `student_profiles`.
- Creates `coding_problem_attempts`, `topic_resource_progress`,
  `development_milestones`, and `communication_sessions`.
- Preserves all existing student data and dormant tables untouched.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "7b42c9e1a308"
down_revision: Union[str, Sequence[str], None] = "2685ae4f59b6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "student_profiles",
        sa.Column(
            "track_focus_topics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )

    op.create_table(
        "coding_problem_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("problem_key", sa.String(length=120), nullable=False),
        sa.Column(
            "dsa_problem_id",
            sa.Integer(),
            sa.ForeignKey("dsa_problems.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("problem_title", sa.String(length=220), nullable=False),
        sa.Column("platform", sa.String(length=40), nullable=False, server_default=sa.text("'LeetCode'")),
        sa.Column("platform_problem_id", sa.String(length=80), nullable=True),
        sa.Column("topic_slug", sa.String(length=80), nullable=False),
        sa.Column("topic_name", sa.String(length=100), nullable=False),
        sa.Column("difficulty", sa.String(length=20), nullable=False, server_default=sa.text("'Medium'")),
        sa.Column("problem_url", sa.String(length=2048), nullable=True),
        sa.Column("attempt_status", sa.String(length=40), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("time_spent_minutes", sa.Integer(), nullable=False, server_default=sa.text("20")),
        sa.Column("assistance_required", sa.String(length=20), nullable=False, server_default=sa.text("'none'")),
        sa.Column("personal_difficulty", sa.Integer(), nullable=False, server_default=sa.text("3")),
        sa.Column("approach_used", sa.String(length=250), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "attempted_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("next_revision_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "attempt_status IN ('not_started', 'attempted_unable', 'solved_independently', "
            "'solved_with_hints', 'solved_after_solution', 'needs_revision')",
            name="ck_coding_attempts_status",
        ),
        sa.CheckConstraint(
            "assistance_required IN ('none', 'hints', 'editorial', 'solution')",
            name="ck_coding_attempts_assistance",
        ),
        sa.CheckConstraint("attempt_number >= 1", name="ck_coding_attempts_number_positive"),
        sa.CheckConstraint("time_spent_minutes BETWEEN 1 AND 360", name="ck_coding_attempts_time_range"),
        sa.CheckConstraint("personal_difficulty BETWEEN 1 AND 5", name="ck_coding_attempts_personal_diff_range"),
    )
    op.create_index("ix_coding_attempts_user_id", "coding_problem_attempts", ["user_id"])
    op.create_index("ix_coding_attempts_problem_key", "coding_problem_attempts", ["problem_key"])
    op.create_index("ix_coding_attempts_dsa_problem_id", "coding_problem_attempts", ["dsa_problem_id"])
    op.create_index("ix_coding_attempts_topic_slug", "coding_problem_attempts", ["topic_slug"])
    op.create_index("ix_coding_attempts_attempted_at", "coding_problem_attempts", ["attempted_at"])
    op.create_index("ix_coding_attempts_next_revision_at", "coding_problem_attempts", ["next_revision_at"])

    op.create_table(
        "topic_resource_progress",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("track_slug", sa.String(length=30), nullable=False),
        sa.Column("topic_slug", sa.String(length=80), nullable=False),
        sa.Column("resource_key", sa.String(length=120), nullable=False),
        sa.Column(
            "resource_type",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'concept'"),
        ),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("next_revision_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "user_id",
            "track_slug",
            "topic_slug",
            "resource_key",
            name="uq_topic_resource_progress_user_resource",
        ),
        sa.CheckConstraint(
            "resource_type IN ('concept', 'exercise', 'interview_q', 'practice_prompt')",
            name="ck_topic_resource_progress_type",
        ),
    )
    op.create_index("ix_topic_res_user_id", "topic_resource_progress", ["user_id"])
    op.create_index("ix_topic_res_track_slug", "topic_resource_progress", ["track_slug"])
    op.create_index("ix_topic_res_topic_slug", "topic_resource_progress", ["topic_slug"])
    op.create_index("ix_topic_res_next_revision", "topic_resource_progress", ["next_revision_at"])

    op.create_table(
        "development_milestones",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("topic_slug", sa.String(length=80), nullable=False),
        sa.Column("project_name", sa.String(length=150), nullable=False),
        sa.Column("milestone_title", sa.String(length=220), nullable=False),
        sa.Column("repository_url", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default=sa.text("'planned'")),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed')",
            name="ck_dev_milestones_status",
        ),
        sa.CheckConstraint("length(trim(milestone_title)) > 0", name="ck_dev_milestones_title_not_blank"),
    )
    op.create_index("ix_dev_milestones_user_id", "development_milestones", ["user_id"])
    op.create_index("ix_dev_milestones_topic_slug", "development_milestones", ["topic_slug"])

    op.create_table(
        "communication_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("topic_slug", sa.String(length=80), nullable=False),
        sa.Column("prompt_title", sa.String(length=220), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default=sa.text("15")),
        sa.Column("confidence_rating", sa.Integer(), nullable=False, server_default=sa.text("3")),
        sa.Column("improvement_notes", sa.Text(), nullable=True),
        sa.Column(
            "practiced_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("duration_minutes BETWEEN 1 AND 180", name="ck_comm_sessions_duration_range"),
        sa.CheckConstraint("confidence_rating BETWEEN 1 AND 5", name="ck_comm_sessions_confidence_range"),
    )
    op.create_index("ix_comm_sessions_user_id", "communication_sessions", ["user_id"])
    op.create_index("ix_comm_sessions_topic_slug", "communication_sessions", ["topic_slug"])
    op.create_index("ix_comm_sessions_practiced_at", "communication_sessions", ["practiced_at"])


def downgrade() -> None:
    op.drop_table("communication_sessions")
    op.drop_table("development_milestones")
    op.drop_table("topic_resource_progress")
    op.drop_table("coding_problem_attempts")
    op.drop_column("student_profiles", "track_focus_topics")
