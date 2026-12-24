"""Add email verification and password recovery without changing legacy users."""
import sqlalchemy as sa
from alembic import op

revision = "20261224_04"
down_revision = "20261220_03"


def upgrade():
    op.create_table(
        "account_links",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("pending", sa.Boolean(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("purpose", sa.String(10)),
        sa.Column("digest", sa.String(64), unique=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM account_links LIMIT 1")).first():
        raise RuntimeError("Back up and reconcile account verification state before downgrading")
    op.drop_table("account_links")
