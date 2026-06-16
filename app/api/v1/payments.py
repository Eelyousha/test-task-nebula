from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import verify_api_key
from app.database import get_db
from app.schemas.payment import (
    CreatePaymentRequest,
    PaymentCreatedResponse,
    PaymentResponse,
)
from app.services.payment_service import PaymentService

router = APIRouter(
    prefix="/api/v1/payments", tags=["payments"], dependencies=[Depends(verify_api_key)]
)

IdempotencyKeyDep = Annotated[str, Header(alias="Idempotency-Key")]
DbSessionDep = Annotated[AsyncSession, Depends(get_db)]


@router.post("", status_code=202)
async def create_payment(
    req: CreatePaymentRequest,
    idempotency_key: IdempotencyKeyDep,
    db: DbSessionDep,
) -> PaymentCreatedResponse:
    service = PaymentService(db)

    existing = await service.get_by_idempotency_key(idempotency_key)
    if existing:
        return PaymentCreatedResponse(
            payment_id=existing.id,
            status=existing.status,
            created_at=existing.created_at,
        )

    payment = await service.create_payment(req, idempotency_key)
    return PaymentCreatedResponse(
        payment_id=payment.id,
        status=payment.status,
        created_at=payment.created_at,
    )


@router.get("/{payment_id}")
async def get_payment(
    payment_id: str,
    db: DbSessionDep,
) -> PaymentResponse:
    try:
        pid = UUID(payment_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payment ID format")

    service = PaymentService(db)
    payment = await service.get_payment_by_id(pid)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    return PaymentResponse.model_validate(payment)
