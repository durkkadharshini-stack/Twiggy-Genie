from fastapi import APIRouter
from pydantic import BaseModel

from backend.auth import create_token

router = APIRouter()


class TokenRequest(BaseModel):
    user_id: int


@router.post("/api/eval/token")
def generate_token(request: TokenRequest):
    return {
        "access_token": create_token(request.user_id),
        "token_type": "bearer"
    }