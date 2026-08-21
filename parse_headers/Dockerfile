FROM public.ecr.aws/lambda/python:3.14

RUN dnf install -y gcc python3.14-devel && \
    dnf clean all

WORKDIR /var/task

COPY parse_headers/requirements.txt requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY shared_src/python/shared ./shared/
COPY parse_headers/*.py ./parse_headers/

ENV PYTHONPATH=/var/task:/var/task/parse_headers

CMD [ "parse_headers.header_lambda.lambda_handler" ]
