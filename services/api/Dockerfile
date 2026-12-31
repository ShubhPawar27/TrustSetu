FROM python:3.11-slim AS base

WORKDIR /app

# Install system dependencies (needed for python-magic and psycopg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser

COPY pyproject.toml .
COPY src ./src
COPY alembic.ini .
COPY alembic ./alembic
COPY run_server.py .

RUN pip install --no-cache-dir .

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "trustsetu.main:app", "--host", "0.0.0.0", "--port", "8000"]
