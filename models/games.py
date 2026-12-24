from pydantic import BaseModel


class GameResponse(BaseModel):
    id: int
    title: str
    genre: str
    platform: str
    price: float
    stock: int
