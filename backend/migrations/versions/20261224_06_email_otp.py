"""Count rejected email codes independently from password failures."""
from alembic import op
import sqlalchemy as sa

revision = "20261224_06"
down_revision = "20261224_05"


def upgrade():
    op.add_column("account_links", sa.Column("otp_attempts", sa.Integer(), nullable=False, server_default="0"))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM account_links WHERE purpose='otp' LIMIT 1")).first():
        raise RuntimeError("Finish outstanding email checks before downgrading")
    op.drop_column("account_links", "otp_attempts")
