# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

"""add club is_approved

Revision ID: 7a0newclubapproval
Revises: 0c0473944989
Create Date: 2024-04-21
"""

from alembic import op
import sqlalchemy as sa


revision = '7a0newclubapproval'
down_revision = '7a09663daf2f'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('clubs') as batch:
        batch.add_column(sa.Column('is_approved', sa.Boolean(), server_default=sa.true(), nullable=False))


def downgrade():
    with op.batch_alter_table('clubs') as batch:
        batch.drop_column('is_approved')
