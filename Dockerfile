FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY cleardom ./cleardom

RUN pip install --no-cache-dir .

ENV PORT=8000
ENV CLEARDOM_DB_PATH=/tmp/cleardom.db
EXPOSE 8000

CMD ["python", "-m", "cleardom", "serve", "--host", "0.0.0.0"]
