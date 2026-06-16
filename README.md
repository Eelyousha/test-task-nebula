# Payment Processing Service

Асинхронный микросервис для обработки платежей с использованием Outbox pattern, RabbitMQ и PostgreSQL.

## Быстрый старт

```bash
docker compose up --build
```

После запуска API будет доступен на `http://localhost:8000`.

## Проверка работоспособности

### 1. Health check

```bash
curl http://localhost:8000/health
# => {"status":"ok"}
```

### 2. Создание платежа

```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -H "X-API-Key: secret-api-key-123" \
  -H "Idempotency-Key: unique-key-1" \
  -d '{
    "amount": "150.50",
    "currency": "USD",
    "description": "Test payment",
    "webhook_url": "https://webhook.site/your-unique-id"
  }'
```

Ожидаемый ответ: `202 Accepted`

```json
{
  "payment_id": "uuid",
  "status": "pending",
  "created_at": "2026-06-16T00:00:00+00:00"
}
```

### 3. Получение информации о платеже

```bash
curl http://localhost:8000/api/v1/payments/{payment_id} \
  -H "X-API-Key: secret-api-key-123"
```

### 4. Идемпотентность

Повторный запрос с тем же `Idempotency-Key` вернёт тот же `payment_id` и статус.

### 5. Просмотр логов

```bash
docker compose logs -f api
docker compose logs -f outbox_publisher
docker compose logs -f consumer
```

### 6. RabbitMQ Management UI

Доступен на `http://localhost:15672` (guest/guest).

## Мониторинг очередей

- `payments.new` — основные сообщения
- `payments.dlq` — Dead Letter Queue (сообщения после 3 неудачных попыток)

## Структура проекта

```
├── app/
│   ├── main.py                # FastAPI приложение
│   ├── config.py              # Конфигурация
│   ├── database.py            # Асинхронная БД
│   ├── models/                # SQLAlchemy модели
│   ├── schemas/               # Pydantic схемы
│   ├── api/v1/                # API эндпоинты
│   ├── services/              # Бизнес-логика
│   └── consumer/              # Consumer обработки платежей
├── migrations/                # Alembic миграции
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── REQUIREMENTS.md
```