# D4: one Postgres image with pgvector AND PostGIS (+ pg_trgm, unaccent).
FROM pgvector/pgvector:pg17

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        postgresql-17-postgis-3 \
        postgresql-17-postgis-3-scripts \
    && rm -rf /var/lib/apt/lists/*

# Enable the extensions on first init of a fresh data directory.
COPY docker/postgres/initdb/010-extensions.sql /docker-entrypoint-initdb.d/010-extensions.sql
