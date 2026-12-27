"""add student profiles and actionable daily task columns

Revision ID: 2685ae4f59b6
Revises: 0f78513ddeff
Create Date: 2026-12-27 05:42:00.000000

Strictly additive migration — preserves all existing student records and leaves
historical tables untouched.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '2685ae4f59b6'
down_revision: Union[str, Sequence[str], None] = '0f78513ddeff'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'student_profiles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('degree', sa.String(length=100), nullable=True),
        sa.Column('branch', sa.String(length=150), nullable=True),
        sa.Column('current_academic_year', sa.String(length=50), nullable=True),
        sa.Column('cgpa', sa.Float(), nullable=True),
        sa.Column('target_placement_date', sa.Date(), nullable=True),
        sa.Column('preferred_industries', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column('expected_salary_range', sa.String(length=80), nullable=True),
        sa.Column('opportunity_preference', sa.String(length=30), server_default=sa.text("'Both'"), nullable=False),
        sa.Column('skill_assessment', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column('daily_study_minutes', sa.Integer(), server_default=sa.text('90'), nullable=False),
        sa.Column('preferred_study_days', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'["Mon","Tue","Wed","Thu","Fri","Sat"]\'::jsonb'), nullable=False),
        sa.Column('enabled_tracks', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text('\'["dsa","aptitude","development","ai_tech","core_cs","communication"]\'::jsonb'), nullable=False),
        sa.Column('priority_subjects', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column('existing_prep_notes', sa.Text(), nullable=True),
        sa.Column('onboarding_completed', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('onboarding_step', sa.Integer(), server_default=sa.text('1'), nullable=False),
        sa.Column('onboarding_completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)', name='ck_student_profiles_cgpa_range'),
        sa.CheckConstraint("opportunity_preference IN ('Internship', 'Full-Time', 'Both')", name='ck_student_profiles_opp_pref'),
        sa.CheckConstraint('daily_study_minutes BETWEEN 15 AND 480', name='ck_student_profiles_daily_minutes'),
        sa.CheckConstraint('onboarding_step BETWEEN 1 AND 5', name='ck_student_profiles_onboarding_step'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_student_profiles_user_id'),
    )
    op.create_index(op.f('ix_student_profiles_user_id'), 'student_profiles', ['user_id'], unique=True)

    # Additive columns on daily_tasks (preserves every existing row)
    op.add_column('daily_tasks', sa.Column('category', sa.String(length=60), server_default=sa.text("'Personal'"), nullable=False))
    op.add_column('daily_tasks', sa.Column('track_slug', sa.String(length=30), nullable=True))
    op.add_column('daily_tasks', sa.Column('topic', sa.String(length=100), nullable=True))
    op.add_column('daily_tasks', sa.Column('difficulty', sa.String(length=20), nullable=True))
    op.add_column('daily_tasks', sa.Column('estimated_minutes', sa.Integer(), server_default=sa.text('30'), nullable=False))
    op.add_column('daily_tasks', sa.Column('platform', sa.String(length=80), server_default=sa.text("'Personal Task'"), nullable=False))
    op.add_column('daily_tasks', sa.Column('resource_url', sa.String(length=2048), nullable=True))
    op.add_column('daily_tasks', sa.Column('status', sa.String(length=20), server_default=sa.text("'pending'"), nullable=False))
    op.add_column('daily_tasks', sa.Column('source_problem_id', sa.Integer(), nullable=True))
    op.add_column('daily_tasks', sa.Column('source_catalog_key', sa.String(length=100), nullable=True))
    op.add_column('daily_tasks', sa.Column('ai_generated', sa.Boolean(), server_default=sa.text('false'), nullable=False))

    op.create_foreign_key(
        'fk_daily_tasks_source_problem_id',
        'daily_tasks',
        'dsa_problems',
        ['source_problem_id'],
        ['id'],
        ondelete='SET NULL',
    )
    op.create_check_constraint(
        'ck_daily_tasks_est_minutes',
        'daily_tasks',
        'estimated_minutes BETWEEN 5 AND 240',
    )
    op.create_check_constraint(
        'ck_daily_tasks_status',
        'daily_tasks',
        "status IN ('pending', 'completed', 'skipped', 'rescheduled')",
    )

    # Backfill existing completed tasks cleanly
    op.execute(
        "UPDATE daily_tasks SET status = CASE WHEN completed THEN 'completed' ELSE 'pending' END"
    )


def downgrade() -> None:
    op.drop_constraint('ck_daily_tasks_status', 'daily_tasks', type_='check')
    op.drop_constraint('ck_daily_tasks_est_minutes', 'daily_tasks', type_='check')
    op.drop_constraint('fk_daily_tasks_source_problem_id', 'daily_tasks', type_='foreignkey')
    op.drop_column('daily_tasks', 'ai_generated')
    op.drop_column('daily_tasks', 'source_catalog_key')
    op.drop_column('daily_tasks', 'source_problem_id')
    op.drop_column('daily_tasks', 'status')
    op.drop_column('daily_tasks', 'resource_url')
    op.drop_column('daily_tasks', 'platform')
    op.drop_column('daily_tasks', 'estimated_minutes')
    op.drop_column('daily_tasks', 'difficulty')
    op.drop_column('daily_tasks', 'topic')
    op.drop_column('daily_tasks', 'track_slug')
    op.drop_column('daily_tasks', 'category')

    op.drop_index(op.f('ix_student_profiles_user_id'), table_name='student_profiles')
    op.drop_table('student_profiles')
