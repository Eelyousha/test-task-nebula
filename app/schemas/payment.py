from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreatePaymentRequest(BaseModel):
    amount: Decimal = Field(decimal_places=2, gt=0)
    currency: str = Field(pattern="^(RUB|USD|EUR)$")
    description: str
    extra_data: dict | None = None
    webhook_url: str


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    payment_id: UUID
    amount: Decimal
    currency: str
    description: str
    extra_data: dict | None
    status: str
    created_at: datetime
    processed_at: datetime | None = None


class PaymentCreatedResponse(BaseModel):
    payment_id: UUID
    status: str
    created_at: datetime
