FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-optional.txt .
RUN pip install --no-cache-dir -r requirements.txt -r requirements-optional.txt

COPY app ./app
COPY corpus ./corpus
COPY eval ./eval

ENV CITEDESK_HOST=0.0.0.0
ENV CITEDESK_PORT=8090
ENV CITEDESK_DATA_DIR=/app/data
ENV CITEDESK_CORPUS_DIR=/app/corpus

EXPOSE 8090

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090"]
