#!/bin/bash

set -e

docker build -t layer-builder .

docker run -d --name layer-builder -v $(pwd):/out layer-builder

docker cp layer-builder:/cyvcf2_layer.zip .
docker cp layer-builder:/duckdb.zip .
docker cp layer-builder:/pyarrow_layer.zip .
docker cp layer-builder:/snowflake-connector-python.zip .
docker cp layer-builder:/typing-extensions.zip .

docker stop layer-builder
docker rm layer-builder