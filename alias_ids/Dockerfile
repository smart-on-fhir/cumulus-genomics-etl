FROM public.ecr.aws/lambda/python:3.14

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv

RUN dnf install -y gcc python3.14-devel && \
    dnf clean all

WORKDIR /var/task

ENV UV_PROJECT_ENVIRONMENT=/var/lang UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --only-group alias_ids --inexact --no-cache

COPY shared_src/python/shared ./shared/
COPY alias_ids/*.py ./

ENV PYTHONPATH=/var/task

CMD [ "alias_id_lambda.lambda_handler" ]
