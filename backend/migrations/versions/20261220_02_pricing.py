"""Store pricing inquiries separately from user accounts."""
from alembic import op
import sqlalchemy as sa

revision = "20261220_02"
down_revision = "20261220_01"


def upgrade():
    op.create_table(
        "pricing_inquiries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("acres_hundredths", sa.Integer(), nullable=False),
        sa.Column("plan", sa.String(24), nullable=False),
        sa.Column("rate_paise", sa.Integer(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("pricing_inquiries")
