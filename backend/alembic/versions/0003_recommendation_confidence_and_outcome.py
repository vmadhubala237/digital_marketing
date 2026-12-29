"""recommendation_confidence_and_outcome

Revision ID: 0003_rec_confidence_outcome
Revises: 0002_sessions_indexes
Create Date: 2026-12-30 01:15:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "0003_rec_confidence_outcome"
down_revision: Union[str, Sequence[str], None] = "0002_sessions_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _cols(table_name: str) -> set[str]:
    return {c["name"] for c in inspect(op.get_bind()).get_columns(table_name)}


def upgrade() -> None:
    cols = _cols("ai_recommendations")
    with op.batch_alter_table("ai_recommendations") as batch_op:
        if "confidence_level" not in cols:
            batch_op.add_column(
                sa.Column("confidence_level", sa.String(length=40), nullable=True, server_default="Medium (70%)")
            )
        if "actual_outcome" not in cols:
            batch_op.add_column(
                sa.Column("actual_outcome", sa.Text(), nullable=True, server_default="")
            )


def downgrade() -> None:
    cols = _cols("ai_recommendations")
    with op.batch_alter_table("ai_recommendations") as batch_op:
        if "actual_outcome" in cols:
            batch_op.drop_column("actual_outcome")
        if "confidence_level" in cols:
            batch_op.drop_column("confidence_level")
