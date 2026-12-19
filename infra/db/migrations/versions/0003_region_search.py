"""Read-only publication surface for observed region dictionaries, without automatic publication."""

from pathlib import Path

from alembic import op

revision = "0003_region_search"
down_revision = "0002_m01_typed"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    raise NotImplementedError("Backup and an explicit data-preserving downgrade are required.")
