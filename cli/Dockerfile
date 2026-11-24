FROM ghcr.io/astral-sh/uv:0.13.9-python3.14-trixie-slim

RUN apt-get update && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*


RUN apt-get update && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY shared_src/python/shared/*.py ./shared/
COPY parse_headers/*.py ./parse_headers/
COPY parse_variants/*.py ./parse_variants/
COPY hydrate_sample/*.py ./hydrate_sample/
COPY iceberg_processor/*.py ./iceberg_processor/
COPY cli/*.py ./cli/

ENV PYTHONPATH=/app

ENTRYPOINT ["python", "-m", "cli"]
CMD ["--help"]
