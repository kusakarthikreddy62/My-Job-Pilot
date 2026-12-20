"""initial schema

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "saved_jobs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("uid", sa.String(128), nullable=False),
        sa.Column("dedupe_key", sa.String(300), nullable=False),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("company", sa.String(300), nullable=False),
        sa.Column("location", sa.String(300)),
        sa.Column("work_mode", sa.String(30)),
        sa.Column("job_type", sa.String(40)),
        sa.Column("salary_text", sa.String(200)),
        sa.Column("url", sa.String(1000), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("skills", sa.JSON, nullable=False),
        sa.Column("posted_at", sa.String(40)),
        sa.Column("last_checked", sa.String(40)),
        sa.Column("saved_at", TZ, nullable=False),
        sa.UniqueConstraint("uid", "dedupe_key", name="uq_saved_user_job"),
    )
    op.create_index("ix_saved_jobs_uid", "saved_jobs", ["uid"])

    op.create_table(
        "applications",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("uid", sa.String(128), nullable=False),
        sa.Column("company", sa.String(300), nullable=False),
        sa.Column("job_title", sa.String(300), nullable=False),
        sa.Column("job_url", sa.String(1000)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("applied_on", sa.Date),
        sa.Column("interview_date", sa.Date),
        sa.Column("reminder_date", sa.Date),
        sa.Column("notes", sa.Text),
        sa.Column("saved_job_id", sa.Integer),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("updated_at", TZ, nullable=False),
    )
    op.create_index("ix_applications_uid", "applications", ["uid"])

    op.create_table(
        "application_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("application_id", sa.Integer, sa.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("uid", sa.String(128), nullable=False),
        sa.Column("from_status", sa.String(20)),
        sa.Column("to_status", sa.String(20), nullable=False),
        sa.Column("at", TZ, nullable=False),
    )
    op.create_index("ix_application_events_application_id", "application_events", ["application_id"])
    op.create_index("ix_application_events_uid", "application_events", ["uid"])

    op.create_table("preferences", sa.Column("uid", sa.String(128), primary_key=True), sa.Column("data", sa.JSON, nullable=False))

    op.create_table(
        "practice_attempts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("uid", sa.String(128), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("item_id", sa.String(60), nullable=False),
        sa.Column("category", sa.String(60)),
        sa.Column("correct", sa.Boolean),
        sa.Column("session_id", sa.String(40)),
        sa.Column("at", TZ, nullable=False),
    )
    op.create_index("ix_practice_attempts_uid", "practice_attempts", ["uid"])

    op.create_table(
        "resume_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("uid", sa.String(128), nullable=False),
        sa.Column("job_title", sa.String(300)),
        sa.Column("score", sa.Integer, nullable=False),
        sa.Column("at", TZ, nullable=False),
    )
    op.create_index("ix_resume_runs_uid", "resume_runs", ["uid"])


def downgrade() -> None:
    for t in ("resume_runs", "practice_attempts", "preferences", "application_events", "applications", "saved_jobs"):
        op.drop_table(t)
