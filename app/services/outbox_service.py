import asyncio
import json
import logging
import signal

import aio_pika
from sqlalchemy import select, update

from app.config import get_settings
from app.database import async_session_factory
from app.models.outbox import Outbox, OutboxStatus

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

logger = logging.getLogger(__name__)

_shutdown_event = asyncio.Event()


def _handle_signal() -> None:
    _shutdown_event.set()


async def publish_outbox_events() -> None:
    settings = get_settings()

    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    channel = await connection.channel()
    await channel.declare_queue(
        settings.payment_queue,
        durable=True,
        arguments={
            "x-dead-letter-exchange": settings.payment_dlx,
            "x-dead-letter-routing-key": settings.payment_dlq,
        },
    )

    try:
        while not _shutdown_event.is_set():
            try:
                async with async_session_factory() as db:
                    stmt = (
                        select(Outbox)
                        .where(Outbox.status == OutboxStatus.pending)
                        .order_by(Outbox.created_at)
                        .limit(10)
                    )
                    result = await db.execute(stmt)
                    events = result.scalars().all()

                    for event in events:
                        try:
                            await channel.default_exchange.publish(
                                aio_pika.Message(
                                    body=json.dumps(event.payload).encode(),
                                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                                ),
                                routing_key=settings.payment_queue,
                            )
                            stmt_upd = (
                                update(Outbox)
                                .where(Outbox.id == event.id)
                                .values(status=OutboxStatus.sent)
                            )
                            await db.execute(stmt_upd)
                            logger.info(
                                "Published outbox event %s for payment %s",
                                event.id,
                                event.payment_id,
                            )
                        except Exception:
                            logger.exception(
                                "Failed to publish outbox event %s", event.id
                            )
                            stmt_upd = (
                                update(Outbox)
                                .where(Outbox.id == event.id)
                                .values(status=OutboxStatus.failed)
                            )
                            await db.execute(stmt_upd)

                    await db.commit()

            except Exception:
                logger.exception("Outbox publisher error")

            await asyncio.sleep(1)
    finally:
        await channel.close()
        await connection.close()
        logger.info("Outbox publisher shut down gracefully")


def run_outbox_publisher() -> None:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.add_signal_handler(signal.SIGTERM, _handle_signal)
    loop.add_signal_handler(signal.SIGINT, _handle_signal)
    try:
        loop.run_until_complete(publish_outbox_events())
    except KeyboardInterrupt:
        pass
    finally:
        loop.close()
