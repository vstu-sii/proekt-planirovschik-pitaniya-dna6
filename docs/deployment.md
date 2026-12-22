# Деплой прототипа

Публичный прототип состоит из backend, PostgreSQL и web-export Expo. В production локальные
заглушки Compose не публикуются.

## Текущее production-состояние (22 декабря 2026 года)

- Web: <https://meal-planner-dna6-web.onrender.com/>.
- API: <https://meal-planner-dna6-api-staging.onrender.com/>; `APP_ENV=production`.
  Слово `staging` осталось только в техническом имени сервиса.
- Оба сервиса Render работают на коммите `4f087c6ce9eef6665ab20b844cf168c0cdd1391f`,
  зафиксированном тегом `v1.0.0-course-final` (также `v0.6.1-demo-delivery`).
- Ветка сервисов: `lab6-delivery-demo`; `Auto Deploy = Off` на время Demo Day.
  PR и документация в этой ветке могут двигаться, но не попадают в прод без
  отдельного деплоя. Не включать автодеплой и не деплоить до 22 декабря, 19:00
  по Волгограду. После этого изменение production — по решению команды.
- PostgreSQL: `meal-planner-dna6-db-dec2026`, бесплатный план, срок до 9 января
  2027 года. Для работы до этой даты подготовить продление или перенос БД заранее;
  подробности в [отчёте лабораторной 7](lab7-delivery.md).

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

## История первой публикации (20 декабря 2026 года)

- Web для пользователей: https://meal-planner-dna6-web.onrender.com/
- API: https://meal-planner-dna6-api-staging.onrender.com/
- На момент первой публикации ветка обоих сервисов была `lab5-delivery-testing`;
  это историческая запись, текущие ветка и настройка автодеплоя указаны выше.
  В `main` рабочая ветка пока не влита по решению команды.
- PostgreSQL: `meal-planner-dna6-db-dec2026`, бесплатный план, срок до 9 января 2027 г.
- API работает с `APP_ENV=production` и GigaChat. Ключ `GIGACHAT_CREDENTIALS`
  хранится только в Render. Технические имена API-сервиса и окружения Render всё ещё
  содержат `staging`; это действующий контур для пользователей, отдельного staging на
  Render сейчас нет.
- 20 декабря 2026 г. web и API получили статус `Live` на коммите `4230e17`.
  Проверены регистрация, чтение профиля, генерация через GigaChat и чтение
  сохранённого плана. Дополнительный web-адрес
  https://meal-planner-dna6-web-lab5.onrender.com/ указывает на тот же API.

Старый адрес API https://meal-planner-dna6-api.onrender.com/ обслуживает версию
лабораторной 3 и больше не используется: его PostgreSQL истёк. Перед истечением
текущей бесплатной БД её нужно перевести на платный план или перенести данные в
другую БД. Иначе пользовательские аккаунты и планы будут потеряны.
