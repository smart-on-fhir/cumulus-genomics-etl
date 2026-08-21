FROM public.ecr.aws/lambda/python:3.14

RUN dnf install -y gcc python3.14-devel && \
    dnf clean all

WORKDIR /var/task

COPY hydrate_sample/requirements.txt requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY shared_src/python/shared ./shared/
COPY hydrate_sample/*.py ./hydrate_sample/

ENV PYTHONPATH=/var/task:/var/task/hydrate_sample

CMD [ "hydrate_sample.sample_lambda.lambda_handler" ]
