"""Store optional non-authentication contact numbers and link signed-in quotes."""
from alembic import op
import sqlalchemy as sa

revision = "20261231_11"
down_revision = "20261230_10"


def upgrade():
    op.add_column("users", sa.Column("contact_phone", sa.String(16)))
    op.add_column("pricing_inquiries", sa.Column("account_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")))
    op.add_column("pricing_inquiries", sa.Column("contact_phone", sa.String(16)))
    op.alter_column("pricing_inquiries", "email", nullable=True)


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM users WHERE contact_phone IS NOT NULL UNION ALL "
                                     "SELECT 1 FROM pricing_inquiries WHERE account_id IS NOT NULL OR email IS NULL")).first():
        raise RuntimeError("Preserve account quote and contact records before downgrade")
    op.alter_column("pricing_inquiries", "email", nullable=False)
    op.drop_column("pricing_inquiries", "contact_phone")
    op.drop_column("pricing_inquiries", "account_id")
    op.drop_column("users", "contact_phone")
