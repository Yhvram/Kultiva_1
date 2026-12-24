"""Keep existing accounts intact while reserving usernames without regard to case."""
from alembic import op
import sqlalchemy as sa

revision = "20261224_05"
down_revision = "20261224_04"


def upgrade():
    op.add_column("users", sa.Column("username", sa.String(30), nullable=True))
    op.create_index("ux_users_username", "users", [sa.text("lower(username)")], unique=True)


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM users WHERE username IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Reconcile saved usernames before downgrading")
    op.drop_index("ux_users_username", table_name="users")
    op.drop_column("users", "username")
