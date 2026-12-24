from pydantic import BaseModel


class UserResponse(BaseModel):
    id: int
    username: str
    balance: float
    is_admin: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
