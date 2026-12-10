FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md ./
COPY app ./app
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl -k "https://gu-st.ru/content/lending/russian_trusted_root_ca_pem.crt" \
       -o /usr/local/share/ca-certificates/russian-trusted-root-ca.crt \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir .

COPY alembic.ini ./
COPY migrations ./migrations
COPY start.sh ./start.sh

EXPOSE 8000

CMD ["sh", "./start.sh"]