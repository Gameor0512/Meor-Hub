"""reporte colaborativo: periodo, asignación por área y comentarios por lámina

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.add_column("presentations", sa.Column("period", sa.String(length=7), nullable=True))
    op.add_column("presentations", sa.Column("collab", JSONType, nullable=True))
    op.create_index("ix_presentations_period", "presentations", ["period"])
    op.create_table(
        "slide_comments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("presentation_id", sa.Uuid(), sa.ForeignKey("presentations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("slide_id", sa.String(length=64), nullable=False),
        sa.Column("parent_id", sa.Uuid(), sa.ForeignKey("slide_comments.id", ondelete="CASCADE"), nullable=True),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("author_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_slide_comments_presentation_id", "slide_comments", ["presentation_id"])
    op.create_index("ix_slide_comments_slide_id", "slide_comments", ["slide_id"])


def downgrade() -> None:
    op.drop_index("ix_slide_comments_slide_id", table_name="slide_comments")
    op.drop_index("ix_slide_comments_presentation_id", table_name="slide_comments")
    op.drop_table("slide_comments")
    op.drop_index("ix_presentations_period", table_name="presentations")
    op.drop_column("presentations", "collab")
    op.drop_column("presentations", "period")
