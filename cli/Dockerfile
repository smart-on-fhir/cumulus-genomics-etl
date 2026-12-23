FROM ghcr.io/astral-sh/uv:0.13.9-python3.14-trixie-slim AS cumulus-genomics-etl

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    make \
    libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock  README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY shared_src/python/shared/ ./shared_src/python/shared/
COPY cli/ ./cli/

ARG ETL_VERSION
RUN [ -z "$ETL_VERSION" ] || sed -i "s/1\!0\.0\.0/$ETL_VERSION/" /app/cli/__init__.py
RUN grep __version__ /app/cli/__init__.py

RUN uv sync --frozen --no-dev --no-editable

ENTRYPOINT ["cumulus-genomics-etl"]
CMD ["--help"]
