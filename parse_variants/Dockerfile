FROM public.ecr.aws/lambda/python:3.14

RUN dnf install -y gcc python3.14-devel && \
    dnf clean all

WORKDIR /var/task

COPY parse_variants/requirements.txt requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY vrs_src/*.py ./vrs_src/
COPY vrs_src/seqrepo ./vrs_src/seqrepo
COPY vrs_src/requirements.txt ./vrs_src/
RUN python -m pip install --no-cache-dir -r ./vrs_src/requirements.txt

COPY shared_src/python/shared ./shared/
COPY parse_variants/*.py ./parse_variants/

# `vrs_src.vrs` imports `parse_variants.parse_annotation`, so the parser must
# remain a package in the Lambda task root.  Retain its directory on the import
# path for the parser's existing top-level sibling imports (for example,
# `import parse_variant`).
ENV PYTHONPATH=/var/task:/var/task/parse_variants

CMD [ "parse_variants.variant_lambda.lambda_handler" ]
