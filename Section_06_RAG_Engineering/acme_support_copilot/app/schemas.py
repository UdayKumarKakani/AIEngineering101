"""Pydantic v2 request and response models — the shape of every API payload."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

OrderStatus = Literal["placed", "shipped", "delivered", "returned", "refunded"]
TicketStatus = Literal["open", "in_progress", "resolved", "closed"]
Priority = Literal["low", "medium", "high"]
Channel = Literal["email", "chat", "whatsapp", "phone"]


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    phone: str
    city: str
    state: str
    created_at: datetime


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_id: int
    product: str
    category: str
    quantity: int
    amount_inr: float
    payment_method: str
    status: OrderStatus
    created_at: datetime


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class TicketCreate(BaseModel):
    customer_id: int
    order_id: str | None = None
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=5, max_length=5000)
    channel: Channel = "email"
    priority: Priority = "medium"


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    order_id: str | None
    subject: str
    message: str
    channel: Channel
    priority: Priority
    status: TicketStatus
    created_at: datetime


class TicketStatusUpdate(BaseModel):
    status: TicketStatus


# ---- Smart inbox (LLM features) ----------------------------------------------
class TriageRequest(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=5, max_length=10000)


class AIRun(BaseModel):
    """Which model answered, and what it cost — returned with every AI response."""

    model: str
    models_tried: list[str]
    latency_ms: int
    cost_inr: float


class TriageResponse(AIRun):
    intent: str
    priority: Priority
    summary: str


class AttachmentResponse(AIRun):
    kind: str
    order_id: str | None
    amount_inr: float | None
    error_message: str | None
    summary: str


# ---- Knowledge answers (RAG) -------------------------------------------------
class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=2000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class Citation(BaseModel):
    n: int
    source: str
    title: str
    page: int


class ChatResponse(AIRun):
    answer: str
    citations: list[Citation]
    refused: bool
    question: str  # the standalone question that was searched (differs from message for follow-ups)
    guardrail: str | None
