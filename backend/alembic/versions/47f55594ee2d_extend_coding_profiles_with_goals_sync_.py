"""extend coding profiles with goals sync metadata and constraints

Revision ID: 47f55594ee2d
Revises: 2147333e20c7
Create Date: 2026-12-26 16:48:09.491448

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '47f55594ee2d'
down_revision: Union[str, Sequence[str], None] = '2147333e20c7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('coding_profiles', sa.Column('target_solved', sa.Integer(), nullable=True))
    op.add_column('coding_profiles', sa.Column('sync_mode', sa.String(length=20), server_default=sa.text("'auto_public'"), nullable=False))
    op.add_column('coding_profiles', sa.Column('is_verified', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('coding_profiles', sa.Column('last_sync_status', sa.String(length=20), nullable=True))
    op.add_column('coding_profiles', sa.Column('last_sync_error', sa.String(length=500), nullable=True))
    op.add_column('coding_profiles', sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))

    # Ensure any pre-existing non-LeetCode rows use manual sync_mode
    op.execute(
        "UPDATE coding_profiles SET sync_mode = 'manual' "
        "WHERE platform IN ('geeksforgeeks', 'hackerrank')"
    )

    op.create_check_constraint(
        'ck_coding_profiles_platform',
        'coding_profiles',
        "platform IN ('leetcode', 'geeksforgeeks', 'hackerrank')",
    )
    op.create_check_constraint(
        'ck_coding_profiles_username_not_blank',
        'coding_profiles',
        'length(trim(username)) > 0',
    )
    op.create_check_constraint(
        'ck_coding_profiles_sync_mode',
        'coding_profiles',
        "sync_mode IN ('auto_public', 'manual')",
    )
    op.create_check_constraint(
        'ck_coding_profiles_last_sync_status',
        'coding_profiles',
        "last_sync_status IS NULL OR last_sync_status IN ('synced', 'manual', 'failed', 'pending')",
    )
    op.create_check_constraint(
        'ck_coding_profiles_total_non_negative',
        'coding_profiles',
        'total_solved IS NULL OR total_solved >= 0',
    )
    op.create_check_constraint(
        'ck_coding_profiles_easy_non_negative',
        'coding_profiles',
        'easy_solved IS NULL OR easy_solved >= 0',
    )
    op.create_check_constraint(
        'ck_coding_profiles_medium_non_negative',
        'coding_profiles',
        'medium_solved IS NULL OR medium_solved >= 0',
    )
    op.create_check_constraint(
        'ck_coding_profiles_hard_non_negative',
        'coding_profiles',
        'hard_solved IS NULL OR hard_solved >= 0',
    )
    op.create_check_constraint(
        'ck_coding_profiles_target_solved_range',
        'coding_profiles',
        'target_solved IS NULL OR target_solved BETWEEN 1 AND 10000',
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('ck_coding_profiles_target_solved_range', 'coding_profiles', type_='check')
    op.drop_constraint('ck_coding_profiles_hard_non_negative', 'coding_profiles', type_='check')
    op.drop_constraint('ck_coding_profiles_medium_non_negative', 'coding_profiles', type_='check')
    op.drop_constraint('ck_coding_profiles_easy_non_negative', 'coding_profiles', type_='check')
    op.drop_constraint('ck_coding_profiles_total_non_negative', 'coding_profiles', type_='check')
    op.drop_constraint('ck_coding_profiles_last_sync_status', 'coding_profiles', type_='check')
    op.drop_constraint('ck_coding_profiles_sync_mode', 'coding_profiles', type_='check')
    op.drop_constraint('ck_coding_profiles_username_not_blank', 'coding_profiles', type_='check')
    op.drop_constraint('ck_coding_profiles_platform', 'coding_profiles', type_='check')

    op.drop_column('coding_profiles', 'updated_at')
    op.drop_column('coding_profiles', 'last_sync_error')
    op.drop_column('coding_profiles', 'last_sync_status')
    op.drop_column('coding_profiles', 'is_verified')
    op.drop_column('coding_profiles', 'sync_mode')
    op.drop_column('coding_profiles', 'target_solved')
