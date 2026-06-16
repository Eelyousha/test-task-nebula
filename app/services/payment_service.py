from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.outbox import Outbox, OutboxStatus
from app.models.payment import Payment, PaymentStatus
from app.schemas.payment import CreatePaymentRequest


class PaymentService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_idempotency_key(self, key: str) -> Payment | None:
        stmt = select(Payment).where(Payment.idempotency_key == key)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_payment(
        self, req: CreatePaymentRequest, idempotency_key: str
    ) -> Payment:
        now = datetime.now(UTC)
        payment = Payment(
            id=uuid4(),
            amount=req.amount,
            currency=req.currency,
            description=req.description,
            extra_data=req.extra_data,
            status=PaymentStatus.pending,
            idempotency_key=idempotency_key,
            webhook_url=req.webhook_url,
            created_at=now,
        )
        self.db.add(payment)
        await self.db.flush()

        outbox = Outbox(
            id=uuid4(),
            payment_id=payment.id,
            event_type="payment.created",
            payload={
                "payment_id": str(payment.id),
                "amount": str(payment.amount),
                "currency": payment.currency,
                "webhook_url": payment.webhook_url,
            },
            status=OutboxStatus.pending,
            created_at=now,
        )
        self.db.add(outbox)

        return payment

    async def get_payment_by_id(self, payment_id: UUID) -> Payment | None:
        stmt = select(Payment).where(Payment.id == payment_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
