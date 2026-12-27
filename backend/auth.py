from datetime import datetime, timedelta, timezone
import jwt

SECRET_KEY = "twiggy-genie-local-secret-key"
ALGORITHM = "HS256"


def create_token(user_id: int):
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc)
        + timedelta(hours=24)
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


def verify_token(token: str):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        return int(payload["sub"])

    except (
        jwt.PyJWTError,
        KeyError,
        ValueError
    ):
        return None