FROM python:3.14-slim

RUN apt-get update && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY cli/requirements.txt ./cli/requirements.txt
RUN python -m pip install --no-cache-dir -r cli/requirements.txt

COPY shared_src/python/shared/*.py ./shared/
COPY parse_headers/*.py ./parse_headers/
COPY parse_variants/*.py ./parse_variants/
COPY hydrate_sample/*.py ./hydrate_sample/
COPY iceberg_processor/*.py ./iceberg_processor/
COPY cli/*.py ./cli/

ENV PYTHONPATH=/app

ENTRYPOINT ["python", "-m", "cli"]
CMD ["--help"]
