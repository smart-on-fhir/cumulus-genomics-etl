FROM public.ecr.aws/lambda/python:3.14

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
RUN cd cyvcf2 && zip -r /cyvcf2_layer.zip .
RUN cd duckdb && zip -r /duckdb.zip .
RUN cd pyarrow && zip -r /pyarrow_layer.zip .
RUN cd typing-extensions && zip -r /typing-extensions.zip .
RUN cd snowflake-connector-python && zip -r /snowflake-connector-python.zip .

ENTRYPOINT ["/bin/bash"]
