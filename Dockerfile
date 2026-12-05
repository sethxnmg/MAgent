FROM python:3.12-slim

ENV MAGENT_HOST=0.0.0.0 \
    MAGENT_PORT=8000 \
    MAGENT_DB_PATH=/data/tasks.sqlite3 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY magent/ magent/

RUN pip install --no-cache-dir ".[web]" \
    && groupadd --system --gid 10001 magent \
    && useradd --system --uid 10001 --gid magent --home-dir /nonexistent magent \
    && mkdir -p /data \
    && chown 10001:10001 /data

USER magent

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/healthz', timeout=2)"

CMD ["python", "-m", "magent.web"]
