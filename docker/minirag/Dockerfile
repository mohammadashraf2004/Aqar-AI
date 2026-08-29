# Application image (security spec §62).
#
# Two stages so the compiler toolchain used to build wheels never ships:
# `build` has gcc and the -dev headers, `runtime` has neither. The runtime
# image runs as an unprivileged user, contains no secrets (everything comes
# from the environment at run time), and pins every base by digest-able tag.

# ── build ─────────────────────────────────────────────────────────
FROM ghcr.io/astral-sh/uv:0.6.14-python3.10-bookworm AS build

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    python3-dev \
    libffi-dev \
    libjpeg-dev \
    libxml2-dev \
    libxslt1-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

COPY src/requirements.txt .
# Install into a self-contained prefix that the runtime stage copies wholesale.
RUN uv pip install -r requirements.txt --system --prefix=/install


# ── runtime ───────────────────────────────────────────────────────
FROM python:3.10-slim-bookworm AS runtime

# Only what the application needs at run time: no compiler, no headers,
# no archive tools (§62).
RUN apt-get update && apt-get install -y --no-install-recommends \
    libjpeg62-turbo \
    libxml2 \
    libxslt1.1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root from here on. The app never needs to write outside /app/assets,
# which is a mounted volume owned by this user.
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home /app --shell /usr/sbin/nologin app

COPY --from=build /install /usr/local

WORKDIR /app
COPY --chown=app:app src/ .
COPY --chown=app:app docker/minirag/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh && mkdir -p /app/assets && chown -R app:app /app/assets

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/healthz || exit 1

ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
