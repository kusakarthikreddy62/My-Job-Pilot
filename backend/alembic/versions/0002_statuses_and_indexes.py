"""rename status 'selected' to 'offer'; add composite indexes

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Data-preserving: existing rows keep their meaning under the new status name.
    op.execute(sa.text("UPDATE applications SET status = 'offer' WHERE status = 'selected'"))
    op.execute(sa.text("UPDATE application_events SET to_status = 'offer' WHERE to_status = 'selected'"))
    op.execute(sa.text("UPDATE application_events SET from_status = 'offer' WHERE from_status = 'selected'"))
    op.create_index("ix_applications_uid_status", "applications", ["uid", "status"])
    op.create_index("ix_practice_attempts_uid_kind", "practice_attempts", ["uid", "kind"])


def downgrade() -> None:
    op.drop_index("ix_practice_attempts_uid_kind", table_name="practice_attempts")
    op.drop_index("ix_applications_uid_status", table_name="applications")
    op.execute(sa.text("UPDATE applications SET status = 'selected' WHERE status = 'offer'"))
    op.execute(sa.text("UPDATE application_events SET to_status = 'selected' WHERE to_status = 'offer'"))
    op.execute(sa.text("UPDATE application_events SET from_status = 'selected' WHERE from_status = 'offer'"))
