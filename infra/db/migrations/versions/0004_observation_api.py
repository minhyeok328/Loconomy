"""Attach version-bound, explicitly released observations to verified display subjects."""

from pathlib import Path

from alembic import op

revision = "0004_observation_api"
down_revision = "0003_region_search"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    raise NotImplementedError("Backup and an explicit data-preserving downgrade are required.")
