FROM --platform=linux/arm64 python:3.12-slim-bookworm

# Pin uv to a specific version for reproducible builds (update as needed)
COPY --from=ghcr.io/astral-sh/uv:0.6.11 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first (cached layer — only rebuilt when lockfile changes)
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project

# Copy only the source files — never the local .venv (which is Python 3.14 on the host)
COPY server.py pyproject.toml uv.lock README.md ./

# Install the project itself into the container's .venv (Python 3.12)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

CMD ["/app/.venv/bin/python", "server.py"]
