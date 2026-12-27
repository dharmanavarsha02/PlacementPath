"""add phase 5 ai mentor intelligence columns and dsa guidance logs

Revision ID: 9e31f4a2b710
Revises: 7b42c9e1a308
Create Date: 2026-12-27 13:20:00.000000

Strictly additive migration:
- Adds `study_mode` and `mentor_preferences` to `student_profiles`.
- Adds nullable `metadata_json` JSONB column to `ai_chat_messages`.
- Creates `dsa_guidance_logs` (isolated from `coding_problem_attempts`).
- Preserves all existing student data and dormant tables untouched.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "9e31f4a2b710"
down_revision: Union[str, Sequence[str], None] = "7b42c9e1a308"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "student_profiles",
        sa.Column(
            "study_mode",
            sa.String(length=25),
            nullable=False,
            server_default=sa.text("'standard'"),
        ),
    )
    op.create_check_constraint(
        "ck_student_profiles_study_mode",
        "student_profiles",
        "study_mode IN ('standard', 'light', 'exam_period')",
    )
    op.add_column(
        "student_profiles",
        sa.Column(
            "mentor_preferences",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )

    op.add_column(
        "ai_chat_messages",
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )

    op.create_table(
        "dsa_guidance_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("problem_key", sa.String(length=120), nullable=False),
        sa.Column("problem_title", sa.String(length=220), nullable=False),
        sa.Column("stage_requested", sa.Integer(), nullable=False),
        sa.Column(
            "explicit_solution_confirmed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "provider",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'deterministic_fallback'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "stage_requested BETWEEN 1 AND 6",
            name="ck_dsa_guidance_logs_stage_range",
        ),
    )
    op.create_index("ix_dsa_guidance_logs_user_id", "dsa_guidance_logs", ["user_id"])
    op.create_index("ix_dsa_guidance_logs_problem_key", "dsa_guidance_logs", ["problem_key"])
    op.create_index("ix_dsa_guidance_logs_created_at", "dsa_guidance_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("dsa_guidance_logs")
    op.drop_column("ai_chat_messages", "metadata_json")
    op.drop_column("student_profiles", "mentor_preferences")
    op.drop_constraint("ck_student_profiles_study_mode", "student_profiles", type_="check")
    op.drop_column("student_profiles", "study_mode")
