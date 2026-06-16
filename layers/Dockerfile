FROM public.ecr.aws/lambda/python:3.14 AS lambda_layer_builder

RUN dnf -y install git gcc gcc-c++ make zlib-devel bzip2-devel xz-devel curl-devel make

WORKDIR /build

RUN mkdir -p cyvcf2/python/lib/python3.12/site-packages
RUN pip install --no-cache-dir cyvcf2 -t cyvcf2/python/lib/python3.14/site-packages

RUN mkdir -p duckdb/python/lib/python3.12/site-packages
RUN pip install --no-cache-dir duckdb -t duckdb/python/lib/python3.14/site-packages

RUN mkdir -p pyarrow/python/lib/python3.12/site-packages
RUN pip install --no-cache-dir pyarrow -t pyarrow/python/lib/python3.14/site-packages

RUN mkdir -p typing-extensions/python/lib/python3.12/site-packages
RUN pip install --no-cache-dir typing-extensions -t typing-extensions/python/lib/python3.14/site-packages

RUN mkdir -p snowflake-connector-python/python/lib/python3.12/site-packages
RUN pip install --no-cache-dir snowflake-connector-python -t snowflake-connector-python/python/lib/python3.14/site-packages

# Create final layer zips
RUN mkdir -p /layers
RUN cd cyvcf2 && zip -r /cyvcf2_layer.zip . && chmod 777 /cyvcf2_layer.zip
RUN cd duckdb && zip -r /duckdb.zip . && chmod 777 /duckdb.zip
RUN cd pyarrow && zip -r /pyarrow_layer.zip . && chmod 777 /pyarrow_layer.zip
RUN cd typing-extensions && zip -r /typing-extensions.zip . && chmod 777 /typing-extensions.zip
RUN cd snowflake-connector-python && zip -r /snowflake-connector-python.zip . && chmod 777 /snowflake-connector-python.zip

FROM public.ecr.aws/aws-cli/aws-cli:latest

RUN mkdir -p /layers
COPY --from=lambda_layer_builder /cyvcf2_layer.zip /duckdb.zip /pyarrow_layer.zip /typing-extensions.zip /snowflake-connector-python.zip /layers/
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh
ENTRYPOINT ["/app/entrypoint.sh"]
