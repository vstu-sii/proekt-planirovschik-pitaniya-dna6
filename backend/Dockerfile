FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.lock ./
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl -k "https://gu-st.ru/content/lending/russian_trusted_root_ca_pem.crt" \
       -o /usr/local/share/ca-certificates/russian-trusted-root-ca.crt \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir -r requirements.lock

COPY app ./app

COPY alembic.ini ./
COPY migrations ./migrations
COPY start.sh ./start.sh

EXPOSE 8000

CMD ["sh", "./start.sh"]
