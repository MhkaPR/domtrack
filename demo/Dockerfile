FROM ghcr-mirror.liara.ir/astral-sh/uv:0.9.5 AS uv
FROM python:3.12-slim

COPY --from=uv /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra demo --no-install-project

COPY README.md ./
COPY domtrack ./domtrack
COPY demo ./demo
RUN uv sync --frozen --no-dev --extra demo

ENV PATH="/app/.venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE="domtrack.demo.config.settings"

EXPOSE 8501

CMD ["/bin/sh", "-c", "python domtrack/demo/manage.py migrate --noinput && exec python domtrack/demo/manage.py runserver 0.0.0.0:8501 --insecure"]
