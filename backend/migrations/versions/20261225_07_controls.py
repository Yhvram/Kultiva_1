"""Add optional crop and plan choices, MFA evidence and platform controls."""
from alembic import op
import sqlalchemy as sa

revision = "20261225_07"
down_revision = "20261224_06"


def upgrade():
    op.add_column("farms", sa.Column("crop", sa.String(100)))
    op.add_column("users", sa.Column("subscription_plan", sa.String(24)))
    op.add_column("auth_sessions", sa.Column("developer_mfa", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        "platform_controls",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("maintenance", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("registration", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("recommendations", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("inquiries", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("model_version", sa.String(128)),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
    )
    op.execute("INSERT INTO platform_controls (id) VALUES (1)")


def downgrade():
    conn = op.get_bind()
    for query in ("SELECT 1 FROM users WHERE subscription_plan IS NOT NULL OR role='developer'",
                  "SELECT 1 FROM farms WHERE crop IS NOT NULL",
                  "SELECT 1 FROM platform_controls WHERE revision > 1"):
        if conn.execute(sa.text(query)).first():
            raise RuntimeError("Reconcile Phase 7 records before downgrading")
    op.drop_table("platform_controls")
    op.drop_column("auth_sessions", "developer_mfa")
    op.drop_column("users", "subscription_plan")
    op.drop_column("farms", "crop")
