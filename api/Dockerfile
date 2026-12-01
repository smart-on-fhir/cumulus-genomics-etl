FROM public.ecr.aws/lambda/python:3.12

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv

WORKDIR /var/task

ENV UV_PROJECT_ENVIRONMENT=/var/lang UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --only-group api --inexact --no-cache


COPY api/src/*.py ./
COPY api/src/async_job ./async_job

CMD [ "routing.lambda_handler" ]