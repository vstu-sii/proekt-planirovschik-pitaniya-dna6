# Деплой прототипа

Публичный прототип состоит из backend, PostgreSQL и web-export Expo. В production локальные
заглушки Compose не публикуются.

## Backend на Render

- Language: `Docker`; Root Directory: `backend`.
- Docker Command: оставить пустым. `backend/start.sh` выполняет миграции и запускает
  Uvicorn на порту `PORT`.
- Health Check Path: `/health`.

Если выбран Python runtime вместо Docker:

- Root Directory: `backend`
- Build Command: `pip install .`
- Start Command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`

Обязательные env:

```env
APP_ENV=production
DATABASE_URL=<Render PostgreSQL external/internal URL>
AI_PROVIDER=gigachat
GIGACHAT_CREDENTIALS=<secret>
GIGACHAT_MODEL=GigaChat-2-Pro
GIGACHAT_FALLBACK_MODEL=GigaChat-2
CORS_ORIGINS=<URL web-клиента>
TRACE_COLLECTOR_URL=
```

GigaChat является провайдером по умолчанию для production. Секрет добавляется только
в настройках Render и не коммитится. Для локального Compose `compose.dev.yml` явно
использует HTTP-заглушку; это позволяет проверять интерфейс без платных вызовов.

## Web-клиент на Render Static Site

- Root Directory: `mobile`
- Build Command: `npm ci && npm run export:web`
- Publish Directory: `dist-web`
- env `EXPO_PUBLIC_API_URL`: публичный URL backend без завершающего `/`.

После создания Static Site его URL добавляется в `CORS_ORIGINS` backend, затем оба сервиса
перезапускаются. Финальные URL фиксируются в корневом README перед сдачей.

## Проверка Product без кода

Откройте URL Static Site, зарегистрируйтесь по email и паролю не короче 12 символов,
затем выберите «1 день»
и нажмите «Продолжить». На втором экране можно отметить продукты дома с количеством,
желаемые продукты и аллергии/исключения. Нажмите «Составить план», затем «Открыть список
покупок». Интерфейс загружает весь проверенный каталог из `GET /api/v1/products` и
отправляет выбор в API. Пожелания мягкие: модель может не включить продукт при конфликте
с запретом, временем или бюджетом. Неизвестные продукты нельзя ввести вручную, пока для
них нет проверенных КБЖУ и цены в серверном каталоге.

Тестовый API-ключ по-прежнему можно использовать через кнопку на экране входа.
Если появляется ошибка 401 после входа, войдите повторно: сессия действует семь дней.
Для тестового ключа проверьте `USER_API_KEYS` у backend. Ошибка сети обычно означает неверный
`EXPO_PUBLIC_API_URL` или отсутствие адреса Static Site в `CORS_ORIGINS`.

## Временный стенд лабораторной 5

- Web: https://meal-planner-dna6-web-lab5.onrender.com/
- API: https://meal-planner-dna6-api-staging.onrender.com/
- Ветка обоих сервисов: `lab5-delivery-testing`; окружение Render: `Staging`.
- PostgreSQL: `meal-planner-dna6-db-dec2026`, бесплатный план, срок до 9 января 2027 г.
- Для стенда задан `AI_PROVIDER=gigachat`; ключ `GIGACHAT_CREDENTIALS` хранится только
  в Render. Коммит `e51d00d` с миграцией авторизации успешно развёрнут 11 декабря 2026 г.
  Протокол 44 реальных генераций приведён в `docs/lab5-evidence.md`.

Старый production PostgreSQL Render истёк и приостановлен. Старые сохранённые планы
не появились в новой базе. По сообщению панели Render, старую базу и данные удалят
через два дня после 10 декабря 2026 г., если её не перевести на платный план.
