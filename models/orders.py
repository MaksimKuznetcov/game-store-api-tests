from datetime import datetime
from pydantic import BaseModel, Field


class OrderResponse(BaseModel):
    id: int
    game_id: int
    activation_key: str = Field(..., pattern=r"^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$")
    price_paid: float
    created_at: datetime
