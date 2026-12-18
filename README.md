# «Конспект»

Учебный full-stack проект: сайт онлайн-школы «Конспект» с чат-ботом поддержки студентов.

Стек: FastAPI, async SQLAlchemy 2.0, Alembic, Pydantic v2, PostgreSQL в Docker или SQLite локально, JWT, WebSocket, HTML/CSS/ES6-модули, nginx, Docker Compose, uv.

## Docker

```bash
cp .env.example .env
make up        # docker compose up --build -d
```

- Чат: http://localhost:8080
- Swagger: http://localhost:8000/docs
- Healthcheck: http://localhost:8000/health

`db` — PostgreSQL 16. `backend` собирается из `backend/Dockerfile`, при старте применяет миграции и запускает uvicorn. `frontend` — `nginx:alpine` со статикой и проксированием `/api` и `/ws`.

```bash
make logs      # docker compose logs -f
make down      # docker compose down
docker compose down -v   # остановить и удалить базу
```

## Локально через uv

```bash
make migrate   # из корня проекта

cd backend
uv sync
uv run uvicorn app.main:app --reload --no-access-log
```

По умолчанию используется SQLite `backend/coursebot.db`. PostgreSQL задаётся через `DATABASE_URL`. Логи идут в консоль и `backend/logs/app.log`.

```bash
cd frontend
python3 -m http.server 5500
```

Фронтенд: http://localhost:5500.

## Структура

```
backend/app/       # FastAPI, модели, бот, роутеры
backend/alembic/   # миграции
backend/tests/     # pytest
frontend/          # index.html, css, js, fonts, nginx.conf
docker-compose.yml
Makefile
.env.example
```

## Переменные окружения

Шаблон — `.env.example`.

| Переменная | Назначение |
| --- | --- |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | База в Docker |
| `DATABASE_URL` | Подключение SQLAlchemy |
| `JWT_SECRET`, `JWT_ALGORITHM` | Подпись JWT |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Время жизни токена |
| `CORS_ORIGINS` | Разрешённые origin |
| `LOG_LEVEL`, `LOG_TO_FILE`, `LOG_FILE` | Логирование |
| `WS_AUTH_TIMEOUT` | Таймаут auth-фрейма WebSocket |
| `FRONTEND_PORT`, `BACKEND_PORT` | Порты в Docker |

## API и curl

Эндпоинты: `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /chat/session`, `GET /chat/history/{session_id}`, `GET /health`. Защищённые запросы — с `Authorization: Bearer <token>`. Сообщения отправляются только через WebSocket.

Ошибки: `{"detail": "...", "code": "..."}`.

```bash
BASE=http://localhost:8000

curl -s $BASE/health

curl -s -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"student@example.com","password":"secret123"}'

TOKEN=$(curl -s -X POST $BASE/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"student@example.com","password":"secret123"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

curl -s $BASE/auth/me -H "Authorization: Bearer $TOKEN"

SESSION_ID=$(curl -s -X POST $BASE/chat/session \
  -H "Authorization: Bearer $TOKEN" \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')

curl -s $BASE/chat/history/$SESSION_ID -H "Authorization: Bearer $TOKEN"
```

Через nginx в Docker пути получают префикс `/api`.

## WebSocket

`ws://localhost:8000/ws/chat?session_id=<id>` локально, `ws://localhost:8080/ws/chat?session_id=<id>` в Docker.

```
→ {"type": "auth", "token": "<JWT>"}
← {"type": "auth_ok", "session_id": 1, "user_id": 1}
→ {"type": "message", "text": "Как оплатить курс?"}
← {"type": "message", "session_id": 1, "user_message": {...}, "bot_message": {...}}
```

JWT передаётся только в первом фрейме. При ошибке авторизации или таймауте 10 секунд сервер отправляет `auth_error` и закрывает соединение с кодом `1008`. Ошибки сообщений приходят как `{"type": "error", "detail": "..."}`. Диалог работает только через WebSocket; без соединения интерфейс покажет ошибку.

## Логика бота

Правила на ключевых словах, без внешних моделей. Темы: доступ к урокам, дедлайны, оплата, возврат, сертификат, техника, вебинары, куратор, домашние задания, помощь, приветствие, прощание и запасной ответ. Правила и ответы — в `backend/app/bot.py`.

## Тесты

```bash
make test
make lint
```

40 тестов: pytest-asyncio (`asyncio_mode = "auto"`), временная SQLite на каждый тест, HTTP через httpx, WebSocket через TestClient. Тесты покрывают авторизацию, сессии и историю, темы бота, WebSocket-обмен и валидацию сообщений. Миграции — `uv run alembic upgrade head`; в Docker применяются при старте.

Makefile: `make up`, `make down`, `make logs`, `make migrate`, `make test`, `make lint`.

## Логи и безопасность

- Пароли хранятся как bcrypt-хэш, `hashed_password` не возвращается.
- JWT подписан HS256 и живёт 60 минут.
- Чужая сессия даёт 403, несуществующая — 404.
- Текст сообщений экранируется на фронтенде.
- Логи пишутся в консоль, файл — при `LOG_TO_FILE=true`; в Docker только в stdout. Каждый эндпоинт пишет одну строку в лог, ошибки — с уровнем WARNING.
