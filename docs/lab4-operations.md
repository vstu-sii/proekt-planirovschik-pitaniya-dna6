# Лабораторная 4 — производственный контур Delivery

## CI/CD и Render

`.github/workflows/ci.yml` выполняет architecture, backend, mobile и Compose smoke на PR и push в `main`. После согласованного merge в `main` переключите API и фронтенд Render на эту ветку и установите у обоих сервисов Settings → Auto-Deploy → **After CI Checks Pass**. Render запустит сборку только после успешных проверок коммита. До merge текущий API остаётся на ветке лабораторной 3. Проверка Quality с `continue-on-error` не считается пройденным качественным порогом: её базовый снимок 13/44 по-прежнему неудовлетворителен.

Для отката найдите ID последнего исправного deploy на странице Deploys. Выполните одну команду:

```sh
RENDER_API_KEY=... sh scripts/rollback-render.sh srv-... dep-...
```

Ключ Render храните в секретном менеджере. Откат API не откатывает миграции PostgreSQL; миграции должны оставаться совместимыми с предыдущей версией. После API rollback через Render API автодеплой остаётся включённым, так что проблемный коммит нужно исправить или временно выключить Auto-Deploy.

## Staging из тех же файлов

```sh
docker compose -f compose.yaml -f compose.staging.yml -f compose.observability.yml up -d --build --wait
```

Staging использует те же образы, сети, health checks и миграции. Override убирает bind mounts исходников и выключает `uvicorn --reload`. Различия: локальные Postgres/LLM mock/tracing stub и локальный Grafana stack; в Render нужны отдельные управляемые сервисы и постоянное хранилище. Секреты и реальные учётные данные не входят в Compose. Перед запуском задайте `GRAFANA_ADMIN_PASSWORD` и параметры Postgres в `.env`.

## Наблюдаемость

Prometheus опрашивает `/metrics`, Alloy собирает логи контейнеров в Loki, Grafana на `localhost:3000` автоматически загружает источники и обзорный дашборд. Трейсы LLM-пайплайна передаются в tracing stub и печатаются в JSON-лог, откуда видны в Loki; поиск по `request_id`. Это event traces, не OpenTelemetry spans. Алерты в Prometheus фиксируют частые резервации токенов и отклонения квоты; для отправки уведомлений нужен Alertmanager и настроенный канал доставки. На Render этот локальный стек не запускается вместе с web service: для продакшена потребуются отдельные Grafana Cloud/Render сервисы и экспорт метрик/логов.

## Лимиты и границы

API атомарно резервирует до `TOKEN_RESERVATION_PER_REQUEST` токенов на генерацию и не более `DAILY_REQUEST_LIMIT` запросов и `DAILY_TOKEN_BUDGET` резервируемых токенов на проверенного пользователя за UTC день. Превышение даёт HTTP 429; события видны в логах и метрике `meal_planner_quota_rejections_total`. Это консервативная оценка, **не фактический расход токенов модели**. Модель и условия переключения описаны в [ADR-005](adr/adr-05-quota-fallback.md). Backend проверяет ингредиенты, ограничения, бюджет и время приготовления кодом; модель не может выполнять авторизацию или запись напрямую.

Для staging и production установите переменную `USER_API_KEYS` в секретах Render, например JSON вида `{"alice":"<случайный-ключ-от-24-символов>","bob":"<другой-ключ>"}`. Ключи выдаются пользователям вне репозитория. Пользователь вводит свой ключ на первом экране. Не задавайте его через `EXPO_PUBLIC_...`: это встроит секрет в общедоступный JS. Если `APP_ENV=production` и ключи не заданы, генерация не работает до настройки. Swagger требует тот же заголовок `X-API-Key`.
