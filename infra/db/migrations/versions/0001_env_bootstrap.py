"""Prepare schema-version visibility for health checks only."""

from alembic import op

revision = "0001_env_bootstrap"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON TABLE public.alembic_version TO loconomy_web")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON TABLE public.alembic_version FROM loconomy_web")
