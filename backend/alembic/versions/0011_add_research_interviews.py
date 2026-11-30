"""add research_id to job_interviews so research opportunities have interview rounds

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-29 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("job_interviews", "job_id", existing_type=sa.Uuid(), nullable=True)
    op.add_column("job_interviews", sa.Column("research_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_job_interviews_research_id",
        "job_interviews",
        "research_opportunities",
        ["research_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_check_constraint(
        "ck_job_interviews_parent",
        "job_interviews",
        "(job_id IS NOT NULL) <> (research_id IS NOT NULL)",
    )
    op.create_index("ix_job_interviews_research_user", "job_interviews", ["research_id", "user_id"])


def downgrade() -> None:
    op.drop_index("ix_job_interviews_research_user", table_name="job_interviews")
    op.drop_constraint("ck_job_interviews_parent", "job_interviews", type_="check")
    op.drop_constraint("fk_job_interviews_research_id", "job_interviews", type_="foreignkey")
    op.execute(sa.text("DELETE FROM job_interviews WHERE job_id IS NULL"))
    op.drop_column("job_interviews", "research_id")
    op.alter_column("job_interviews", "job_id", existing_type=sa.Uuid(), nullable=False)
