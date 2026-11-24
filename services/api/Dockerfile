FROM python:3.11-slim AS base

WORKDIR /app

# Install system dependencies (needed for python-magic and psycopg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]"

# Copy source
COPY . .

EXPOSE 8000

CMD ["uvicorn", "trustsetu.main:app", "--host", "0.0.0.0", "--port", "8000"]
