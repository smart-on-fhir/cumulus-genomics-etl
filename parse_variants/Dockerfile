FROM public.ecr.aws/lambda/python:3.14

RUN dnf install -y gcc python3.14-devel && \
    dnf clean all

WORKDIR /var/task

COPY parse_variants/requirements.txt requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY shared_src/python/shared ./shared/
COPY parse_variants/*.py ./

ENV PYTHONPATH=/var/task

CMD [ "variant_lambda.lambda_handler" ]
