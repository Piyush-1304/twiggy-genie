from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, extract_bearer_token
from app.database.session import get_db
from app.models.user import User
from app.services.auth_service import get_user_with_profile


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    token = extract_bearer_token(authorization)
    payload = decode_access_token(token)
    return get_user_with_profile(db, str(payload["sub"]))


def get_optional_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    if not authorization:
        return None
    token = extract_bearer_token(authorization)
    payload = decode_access_token(token)
    return get_user_with_profile(db, str(payload["sub"]))
