"""M01 typed storage; publication and model-specific tables are deliberately excluded."""

from pathlib import Path

from alembic import op

revision = "0002_m01_typed"
down_revision = "0001_env_bootstrap"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    raise NotImplementedError("Backup and an explicit data-preserving downgrade are required.")
