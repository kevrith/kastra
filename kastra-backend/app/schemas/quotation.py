import uuid
from datetime import datetime, timezone
from decimal import Decimal

from pydantic import BaseModel, computed_field, field_validator

from app.schemas.client import ClientOut
from app.utils.doc_links import public_pdf_code


class QuotationChargeCreate(BaseModel):
    description: str
    amount: Decimal
    vat_exempt: bool = False
    sort_order: int = 0


class QuotationChargeOut(BaseModel):
    id: uuid.UUID
    description: str
    amount: Decimal
    vat_exempt: bool
    sort_order: int

    model_config = {"from_attributes": True}


class QuotationItemCreate(BaseModel):
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_pct: Decimal = Decimal("0")
    vat_exempt: bool = False
    sort_order: int = 0

    @field_validator("quantity")
    @classmethod
    def quantity_must_be_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Must be greater than zero")
        return v

    @field_validator("unit_price")
    @classmethod
    def unit_price_non_negative(cls, v: Decimal) -> Decimal:
        if v < 0:
            raise ValueError("Unit price cannot be negative")
        return v


class QuotationItemOut(BaseModel):
    id: uuid.UUID
    description: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal
    discount_pct: Decimal
    vat_exempt: bool
    sort_order: int

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def discount_amount(self) -> Decimal:
        return (self.quantity * self.unit_price * self.discount_pct / 100).quantize(Decimal("0.01"))


class QuotationNoteOut(BaseModel):
    id: uuid.UUID
    body: str
    created_at: datetime
    author_name: str = ""

    model_config = {"from_attributes": True}


class QuotationCreate(BaseModel):
    client_id: uuid.UUID | None = None
    items: list[QuotationItemCreate] = []
    charges: list[QuotationChargeCreate] = []
    project_description: str | None = None
    notes: str | None = None
    expires_at: datetime | None = None
    discount_pct: Decimal = Decimal("0")
    wht_pct: Decimal = Decimal("0")
    currency: str = "KES"
    exchange_rate: Decimal = Decimal("1")
    status: str = "draft"

    @field_validator("status")
    @classmethod
    def valid_create_status(cls, v: str) -> str:
        if v not in ("draft", "pending"):
            raise ValueError("status must be draft or pending")
        return v

    @field_validator("currency")
    @classmethod
    def valid_currency(cls, v: str) -> str:
        v = (v or "KES").upper().strip()
        if len(v) != 3 or not v.isalpha():
            raise ValueError("currency must be a 3-letter ISO code, e.g. KES, USD, EUR")
        return v

    @field_validator("exchange_rate")
    @classmethod
    def valid_exchange_rate(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("exchange_rate must be greater than zero")
        return v


class QuotationUpdate(BaseModel):
    client_id: uuid.UUID | None = None
    items: list[QuotationItemCreate] | None = None
    charges: list[QuotationChargeCreate] | None = None
    project_description: str | None = None
    notes: str | None = None
    expires_at: datetime | None = None
    discount_pct: Decimal | None = None
    wht_pct: Decimal | None = None
    currency: str | None = None
    exchange_rate: Decimal | None = None


class ConvertItemQty(BaseModel):
    sort_order: int
    quantity: Decimal


class ConvertRequest(BaseModel):
    lpo_number: str | None = None
    item_quantities: list[ConvertItemQty] | None = None  # if None, copies full quotation quantities


class QuotationStatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        allowed = {"draft", "pending", "accepted", "declined", "expired"}
        if v not in allowed:
            raise ValueError(f"Status must be one of {allowed}")
        return v


class QuotationReopen(BaseModel):
    expires_at: datetime | None = None


class QuotationOut(BaseModel):
    id: str

    @computed_field
    @property
    def public_token(self) -> str:
        """Secret code for this quotation's public links (see app/utils/doc_links.py)."""
        return public_pdf_code("quotation", self.id)

    client_id: uuid.UUID | None
    client: ClientOut | None
    created_by: uuid.UUID
    status: str
    currency: str
    exchange_rate: Decimal
    subtotal: Decimal
    total_discount: Decimal
    charges_total: Decimal
    discount_pct: Decimal
    wht_pct: Decimal
    wht_amount: Decimal
    vat_amount: Decimal
    grand_total: Decimal
    notes: str | None
    project_description: str | None
    decline_reason: str | None
    expires_at: datetime | None
    converted_to_invoice: bool
    invoice_id: str | None
    accepted_at: datetime | None
    items: list[QuotationItemOut]
    charges: list[QuotationChargeOut]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def is_expired(self) -> bool:
        if self.status not in ("draft", "pending") or self.expires_at is None:
            return False
        return self.expires_at < datetime.now(timezone.utc)

    @computed_field
    @property
    def kes_equivalent(self) -> Decimal:
        return (self.grand_total * self.exchange_rate).quantize(Decimal("0.01"))


class QuotationListOut(BaseModel):
    id: str
    client: ClientOut | None
    status: str
    currency: str
    grand_total: Decimal
    project_description: str | None
    expires_at: datetime | None
    converted_to_invoice: bool
    created_at: datetime

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def is_expired(self) -> bool:
        if self.status not in ("draft", "pending") or self.expires_at is None:
            return False
        return self.expires_at < datetime.now(timezone.utc)
