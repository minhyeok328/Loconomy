FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM python:3.12.16-slim-bookworm
COPY --from=uv /uv /bin/uv
WORKDIR /workspace
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
COPY apps/backend/pyproject.toml apps/backend/pyproject.toml
COPY pipelines/pyproject.toml pipelines/pyproject.toml
COPY ml/pyproject.toml ml/pyproject.toml
RUN uv sync --locked --no-default-groups --only-group tracking --no-install-workspace
COPY infra/docker/tracking.py /workspace/tracking.py
RUN useradd --create-home app && install -d -o app -g app /artifacts
USER app
CMD ["/workspace/.venv/bin/python", "/workspace/tracking.py"]
