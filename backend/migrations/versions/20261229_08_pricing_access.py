"""Preserve quote inputs and move developer grants into the database."""
from alembic import op
import sqlalchemy as sa

revision = "20261229_08"
down_revision = "20261225_07"


def upgrade():
    op.add_column("users", sa.Column("developer_grants", sa.Integer()))
    op.execute("UPDATE users SET developer_grants = -1 WHERE role = 'developer'")
    op.add_column("pricing_inquiries", sa.Column("area", sa.String(32)))
    op.add_column("pricing_inquiries", sa.Column("area_unit", sa.String(8)))
    op.add_column("pricing_inquiries", sa.Column("monthly_paise", sa.BigInteger()))


def downgrade():
    conn = op.get_bind()
    if (conn.execute(sa.text("SELECT 1 FROM pricing_inquiries WHERE area IS NOT NULL")).first()
            or conn.execute(sa.text("SELECT 1 FROM users WHERE developer_grants IS NOT NULL")).first()):
        raise RuntimeError("Reconcile developer grants and unit-based quotes before downgrade")
    for column in ("monthly_paise", "area_unit", "area"):
        op.drop_column("pricing_inquiries", column)
    op.drop_column("users", "developer_grants")
