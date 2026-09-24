FROM public.ecr.aws/lambda/python:3.12

WORKDIR /var/task

COPY api/src/requirements.txt requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY api/src/*.py ./
COPY api/src/async_job ./async_job

CMD [ "routing.lambda_handler" ]