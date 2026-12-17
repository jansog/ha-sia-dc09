FROM ghcr.io/home-assistant/base:latest

RUN apk add --no-cache python3 py3-cryptography

COPY testmottak.py index.html /app/

CMD ["python3", "-u", "/app/testmottak.py"]
