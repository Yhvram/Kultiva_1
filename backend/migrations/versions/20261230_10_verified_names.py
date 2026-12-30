"""Keep unconfirmed identifiers outside the registered account namespace."""
from alembic import op
import sqlalchemy as sa

revision = "20261230_10"
down_revision = "20261230_09"


def upgrade():
    op.add_column("account_links", sa.Column("pending_username", sa.String(30)))
    op.execute("UPDATE account_links SET pending_username=(SELECT username FROM users WHERE id=user_id) WHERE pending")
    op.execute("UPDATE users SET username=NULL,email=NULL WHERE id IN (SELECT user_id FROM account_links WHERE pending)")
    op.create_index("uq_pending_signup_email", "account_links", ["email"], unique=True,
                    postgresql_where=sa.text("pending"), sqlite_where=sa.text("pending"))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM account_links WHERE pending")).first():
        raise RuntimeError("Reconcile pending signups before downgrade")
    op.drop_index("uq_pending_signup_email", table_name="account_links")
    op.drop_column("account_links", "pending_username")
