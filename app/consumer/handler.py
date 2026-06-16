import asyncio
import logging
import random
from datetime import UTC, datetime

import httpx
from faststream import FastStream, Logger
from faststream.rabbit import ExchangeType, RabbitBroker, RabbitExchange, RabbitQueue
from sqlalchemy import select

from app.config import get_settings
from app.database import async_session_factory
from app.models.payment import Payment, PaymentStatus

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

settings = get_settings()

broker = RabbitBroker(settings.rabbitmq_url)

dlx_exchange = RabbitExchange(
    settings.payment_dlx,
    type=ExchangeType.DIRECT,
    durable=True,
)

dlq_queue = RabbitQueue(
    settings.payment_dlq,
    durable=True,
)


async def _process_payment(message: dict, logger: Logger) -> None:
    payment_id = message["payment_id"]
    amount = message["amount"]
    currency = message["currency"]
    webhook_url = message.get("webhook_url", "")

    delay = random.uniform(2, 5)
    await asyncio.sleep(delay)

    success = random.random() < 0.9
    new_status = PaymentStatus.succeeded if success else PaymentStatus.failed

    async with async_session_factory() as db:
        stmt = select(Payment).where(Payment.id == payment_id)
        result = await db.execute(stmt)
        payment = result.scalar_one_or_none()

        if not payment:
            logger.error(f"Payment {payment_id} not found")
            raise ValueError(f"Payment {payment_id} not found in DB")

        payment.status = new_status
        payment.processed_at = datetime.now(UTC)
        await db.commit()

    webhook_payload = {
        "payment_id": payment_id,
        "status": new_status.value,
        "amount": amount,
        "currency": currency,
    }

    for attempt in range(settings.max_retries):
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    webhook_url, json=webhook_payload, timeout=10.0
                )
                if resp.is_success:
                    logger.info(f"Webhook sent successfully for payment {payment_id}")
                    return
                logger.warning(
                    f"Webhook returned {resp.status_code} for payment {payment_id} (attempt {attempt + 1})"
                )
        except httpx.RequestError as e:
            logger.warning(
                f"Webhook failed for payment {payment_id} (attempt {attempt + 1}): {e}"
            )

        if attempt < settings.max_retries - 1:
            await asyncio.sleep(2**attempt)

    logger.error(
        f"Webhook failed after {settings.max_retries} attempts for payment {payment_id}"
    )


@broker.subscriber(
    RabbitQueue(
        settings.payment_queue,
        durable=True,
        arguments={
            "x-dead-letter-exchange": settings.payment_dlx,
            "x-dead-letter-routing-key": settings.payment_dlq,
        },
    ),
    RabbitExchange("payments", type=ExchangeType.DIRECT, durable=True),
)
async def handle_payment(message: dict, logger: Logger) -> None:
    last_exception: Exception | None = None
    for attempt in range(settings.max_retries):
        try:
            await _process_payment(message, logger)
            return
        except Exception as e:
            last_exception = e
            logger.warning(
                f"Attempt {attempt + 1} failed for {message.get('payment_id')}: {e}"
            )
            if attempt < settings.max_retries - 1:
                await asyncio.sleep(2**attempt)

    msg = f"All {settings.max_retries} attempts failed for payment {message.get('payment_id')}"
    logger.error(msg)
    if last_exception:
        raise last_exception
    raise RuntimeError(msg)


@broker.subscriber(dlq_queue, dlx_exchange)
async def handle_dlq(message: dict, logger: Logger) -> None:
    logger.error(f"Dead letter received: {message}")


def run_consumer() -> None:
    asyncio.run(FastStream(broker).run())
