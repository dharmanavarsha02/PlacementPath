"""add phase 6 career consolidation tables and columns

Revision ID: c8a4f2d19b30
Revises: 9e31f4a2b710
Create Date: 2026-12-27 22:40:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c8a4f2d19b30"
down_revision: Union[str, Sequence[str], None] = "9e31f4a2b710"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


EXPANDED_APPLICATION_STATUSES = (
    "status IN ("
    "'Saved', 'Applied', "
    "'Assessment', 'Assessment scheduled', 'Assessment completed', "
    "'Interview', 'Interview scheduled', 'Interview completed', "
    "'Selected', 'Offer received', 'Rejected', 'Withdrawn'"
    ")"
)


def upgrade() -> None:
    # 1. Upgrade applications (strictly additive, preserves all existing rows)
    op.drop_constraint("ck_applications_status", "applications", type_="check")
    op.alter_column(
        "applications",
        "status",
        existing_type=sa.String(length=20),
        type_=sa.String(length=40),
        existing_nullable=False,
    )
    op.create_check_constraint(
        "ck_applications_status",
        "applications",
        EXPANDED_APPLICATION_STATUSES,
    )
    op.add_column("applications", sa.Column("job_description", sa.Text(), nullable=True))
    op.add_column(
        "applications",
        sa.Column("resume_version_used", sa.String(length=150), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column("interview_date", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("applications", sa.Column("follow_up_date", sa.Date(), nullable=True))
    op.add_column(
        "applications",
        sa.Column(
            "status_history",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )

    # 2. Upgrade portfolios (strictly additive)
    op.add_column("portfolios", sa.Column("portfolio_url", sa.String(length=500), nullable=True))
    op.add_column("portfolios", sa.Column("phone", sa.String(length=40), nullable=True))
    op.add_column("portfolios", sa.Column("location", sa.String(length=150), nullable=True))
    op.add_column("portfolios", sa.Column("headline", sa.String(length=200), nullable=True))
    op.add_column(
        "portfolios",
        sa.Column(
            "achievements",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column(
        "portfolios",
        sa.Column(
            "external_ai_resume_consent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    # 3. Upgrade portfolio_projects (strictly additive)
    op.add_column(
        "portfolio_projects",
        sa.Column(
            "tech_stack",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column("portfolio_projects", sa.Column("github_url", sa.String(length=500), nullable=True))
    op.add_column("portfolio_projects", sa.Column("live_url", sa.String(length=500), nullable=True))
    op.add_column(
        "portfolio_projects",
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'In Progress'"),
        ),
    )
    op.add_column("portfolio_projects", sa.Column("contributions", sa.Text(), nullable=True))
    op.add_column(
        "portfolio_projects",
        sa.Column(
            "features",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column("portfolio_projects", sa.Column("challenges", sa.Text(), nullable=True))
    op.add_column("portfolio_projects", sa.Column("architecture_overview", sa.Text(), nullable=True))
    op.add_column("portfolio_projects", sa.Column("verified_metrics", sa.Text(), nullable=True))
    op.add_column(
        "portfolio_projects",
        sa.Column(
            "included_in_resume",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "portfolio_projects",
        sa.Column("source_milestone_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_portfolio_projects_source_milestone",
        "portfolio_projects",
        "development_milestones",
        ["source_milestone_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 4. New table: resume_builder_versions
    op.create_table(
        "resume_builder_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_name", sa.String(length=150), nullable=False),
        sa.Column(
            "template_key",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'classic_ats'"),
        ),
        sa.Column("target_role", sa.String(length=150), nullable=True),
        sa.Column(
            "is_primary",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "section_order",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text(
                "'[\"summary\",\"education\",\"skills\",\"projects\",\"experience\",\"certifications\",\"achievements\"]'::jsonb"
            ),
        ),
        sa.Column(
            "content_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "pending_suggestions",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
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
        sa.CheckConstraint("length(trim(version_name)) > 0", name="ck_resume_builder_name_not_blank"),
        sa.CheckConstraint(
            "template_key IN ('classic_ats', 'modern_clean', 'compact_tech')",
            name="ck_resume_builder_template",
        ),
    )
    op.create_index("ix_resume_builder_versions_user_id", "resume_builder_versions", ["user_id"])

    # 5. New table: interview_question_attempts
    op.create_table(
        "interview_question_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("question_key", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("difficulty", sa.String(length=25), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("written_answer", sa.Text(), nullable=False),
        sa.Column("confidence_level", sa.Integer(), nullable=False, server_default=sa.text("3")),
        sa.Column("improvement_notes", sa.Text(), nullable=True),
        sa.Column(
            "needs_reattempt",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column(
            "matched_concepts",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "missed_concepts",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("confidence_level BETWEEN 1 AND 5", name="ck_iq_attempt_confidence"),
        sa.CheckConstraint("attempt_number >= 1", name="ck_iq_attempt_num_pos"),
        sa.CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="ck_iq_attempt_score"),
    )
    op.create_index("ix_interview_question_attempts_user_id", "interview_question_attempts", ["user_id"])
    op.create_index("ix_interview_question_attempts_qkey", "interview_question_attempts", ["question_key"])

    # 6. New table: company_prep_plans
    op.create_table(
        "company_prep_plans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("company_name", sa.String(length=200), nullable=False),
        sa.Column("role_title", sa.String(length=200), nullable=False),
        sa.Column(
            "application_id",
            sa.Integer(),
            sa.ForeignKey("applications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "opportunity_id",
            sa.Integer(),
            sa.ForeignKey("job_opportunities.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("job_description", sa.Text(), nullable=True),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column(
            "plan_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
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
        sa.CheckConstraint("length(trim(company_name)) > 0", name="ck_company_prep_company_not_blank"),
        sa.CheckConstraint("length(trim(role_title)) > 0", name="ck_company_prep_role_not_blank"),
    )
    op.create_index("ix_company_prep_plans_user_id", "company_prep_plans", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_company_prep_plans_user_id", table_name="company_prep_plans")
    op.drop_table("company_prep_plans")

    op.drop_index("ix_interview_question_attempts_qkey", table_name="interview_question_attempts")
    op.drop_index("ix_interview_question_attempts_user_id", table_name="interview_question_attempts")
    op.drop_table("interview_question_attempts")

    op.drop_index("ix_resume_builder_versions_user_id", table_name="resume_builder_versions")
    op.drop_table("resume_builder_versions")

    op.drop_constraint(
        "fk_portfolio_projects_source_milestone",
        "portfolio_projects",
        type_="foreignkey",
    )
    for col in (
        "source_milestone_id",
        "included_in_resume",
        "verified_metrics",
        "architecture_overview",
        "challenges",
        "features",
        "contributions",
        "status",
        "live_url",
        "github_url",
        "tech_stack",
    ):
        op.drop_column("portfolio_projects", col)

    for col in (
        "external_ai_resume_consent",
        "achievements",
        "headline",
        "location",
        "phone",
        "portfolio_url",
    ):
        op.drop_column("portfolios", col)

    for col in (
        "status_history",
        "follow_up_date",
        "interview_date",
        "resume_version_used",
        "job_description",
    ):
        op.drop_column("applications", col)

    op.drop_constraint("ck_applications_status", "applications", type_="check")
    op.alter_column(
        "applications",
        "status",
        existing_type=sa.String(length=40),
        type_=sa.String(length=20),
        existing_nullable=False,
    )
    op.create_check_constraint(
        "ck_applications_status",
        "applications",
        "status IN ('Applied', 'Assessment', 'Interview', 'Selected', 'Rejected')",
    )
