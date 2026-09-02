FROM public.ecr.aws/lambda/python:3.14

RUN dnf install -y gcc python3.14-devel && \
    dnf clean all

WORKDIR /var/task

COPY iceberg_processor/requirements.txt requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY shared_src/python/shared ./shared/
COPY iceberg_processor/*.py ./iceberg_processor/

ENV PYTHONPATH=/var/task:/var/task/iceberg_processor

CMD [ "iceberg_processor.iceberg_lambda.lambda_handler" ]
