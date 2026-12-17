FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM python:3.12.16-slim-bookworm
COPY --from=uv /uv /bin/uv
WORKDIR /workspace
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
COPY apps/backend/pyproject.toml apps/backend/pyproject.toml
COPY pipelines/pyproject.toml pipelines/pyproject.toml
COPY ml/pyproject.toml ml/pyproject.toml
RUN uv sync --locked --no-default-groups --no-install-workspace --package loconomy-api
COPY apps/backend/src apps/backend/src
RUN uv sync --locked --no-default-groups --no-editable --package loconomy-api
COPY infra/db/alembic.ini infra/db/alembic.ini
COPY infra/db/migrations infra/db/migrations
ENV PATH="/workspace/.venv/bin:$PATH"
RUN useradd --create-home app
USER app
CMD ["uvicorn", "loconomy_api.app:create_api", "--factory", "--host", "0.0.0.0", "--port", "8000"]
