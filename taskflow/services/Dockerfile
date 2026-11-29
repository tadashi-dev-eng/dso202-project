FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

ARG SERVICE_NAME
COPY _shared /app/_shared
COPY ${SERVICE_NAME} /app/service

ENV PYTHONPATH=/app
ENV SERVICE_NAME=${SERVICE_NAME}

EXPOSE 8000
CMD ["uvicorn", "service.main:app", "--host", "0.0.0.0", "--port", "8000"]