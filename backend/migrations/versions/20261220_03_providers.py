"""Allow verified phone and Google identities for farmers."""
from alembic import op
import sqlalchemy as sa

revision = "20261220_03"
down_revision = "20261220_02"


def upgrade():
    with op.batch_alter_table("users") as users:
        users.alter_column("email", existing_type=sa.String(255), nullable=True)
        for name, size in (("phone", 16), ("external_id", 255)):
            users.add_column(sa.Column(name, sa.String(size)))
            users.create_unique_constraint("uq_users_" + name, [name])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM users WHERE external_id IS NOT NULL")).first():
        raise RuntimeError("Migrate external accounts before removing provider support")
    with op.batch_alter_table("users") as users:
        for name in ("phone", "external_id"):
            users.drop_constraint("uq_users_" + name, type_="unique")
            users.drop_column(name)
        users.alter_column("email", existing_type=sa.String(255), nullable=False)
