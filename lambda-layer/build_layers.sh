#!/bin/bash

set -e

docker build -t layer-builder .

docker run --rm -v $(pwd):/out layer-builder bash -c "
  cp /cyvcf2_layer.zip /out/ &&
  cp /pyarrow_layer.zip /out/
"
