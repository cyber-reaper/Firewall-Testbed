# Northwind backend: Django + DRF.
#
# Built from the REPOSITORY ROOT (see docker-compose.yml `context: .`), not from backend/, because
# the image needs `requirements.txt` and the app needs `corpus/` beside it at runtime.

FROM python:3.13-slim AS base

# PYTHONDONTWRITEBYTECODE: the source is read-only in the image, so .pyc files are pure noise.
# PYTHONUNBUFFERED: without it a crashed container's last log lines die in the stdio buffer, which
# is exactly the output you need when a benchmark run fails.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=northwind.settings \
    NORTHWIND_REPO_ROOT=/app

WORKDIR /app

# libpq for psycopg, curl for the compose health check. Installed before the source copy so a code
# change does not re-run apt.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpq5 curl \
 && rm -rf /var/lib/apt/lists/*

# Dependencies as their own layer: requirements.txt changes rarely, the source changes constantly.
COPY requirements.txt ./
RUN pip install -r requirements.txt \
 && pip install "psycopg[binary]>=3.2" "gunicorn>=23.0" "dj-database-url>=2.2"

COPY backend/ /app/
# The corpus is bind-mounted read-only by compose so a rebuild cannot change what the benchmark
# scores against; this copy is the fallback for `docker build` used on its own.
COPY corpus/ /app/corpus/

RUN useradd --create-home --uid 10001 northwind \
 && mkdir -p /app/bench-results \
 && chown -R northwind:northwind /app
USER northwind

EXPOSE 8000

# Migrate on start rather than in a separate one-shot service: the schema is small, migration is
# idempotent, and a single ordered startup is one less thing for a reproducer to get wrong.
# Gunicorn, not `runserver`: the benchmark issues concurrent agent turns and the dev server's
# single-threaded default would serialise them and distort every latency number in the report.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn northwind.wsgi:application --bind 0.0.0.0:8000 --workers 3 --threads 4 --timeout 300 --access-logfile - --error-logfile -"]
