"""Add submitted survey references and assigned farm monitors."""
from alembic import op
import sqlalchemy as sa

revision = "20261230_09"
down_revision = "20261229_08"


def upgrade():
    op.add_column("farms", sa.Column("monitor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")))
    op.create_index("ix_farms_monitor_id", "farms", ["monitor_id"])
    op.add_column("farms", sa.Column("parcel", sa.JSON()))
    op.add_column("farms", sa.Column("submission_key", sa.String(64)))
    op.create_unique_constraint("uq_farms_submission_key", "farms", ["submission_key"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM farms WHERE parcel IS NOT NULL OR monitor_id IS NOT NULL")).first():
        raise RuntimeError("Preserve parcel and monitoring records before downgrade")
    op.drop_constraint("uq_farms_submission_key", "farms", type_="unique")
    op.drop_index("ix_farms_monitor_id", table_name="farms")
    for column in ("submission_key", "parcel", "monitor_id"):
        op.drop_column("farms", column)
