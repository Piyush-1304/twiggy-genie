import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.constants import CITY_DEFAULT_COORDS
from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserProfile
from app.schemas.auth import (
    AuthTokenResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserProfileResponse,
    UserResponse,
)


def _to_user_response(user: User) -> UserResponse:
    profile = user.profile
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        is_eval_user=user.is_eval_user,
        profile=UserProfileResponse(
            user_id=profile.user_id,
            address=profile.address,
            city=profile.city,
            diet=profile.diet,
            allergens=list(profile.allergens or []),
            default_budget=profile.default_budget,
            address_lat=profile.address_lat,
            address_lng=profile.address_lng,
            updated_at=profile.updated_at,
        ),
    )


def get_user_with_profile(db: Session, user_id: str) -> User:
    stmt = select(User).options(joinedload(User.profile)).where(User.id == user_id)
    user = db.scalars(stmt).first()
    if user is None:
        raise NotFoundError("User not found.")
    return user


def register_user(db: Session, payload: RegisterRequest) -> AuthTokenResponse:
    existing = db.scalars(select(User).where(User.email == payload.email)).first()
    if existing is not None:
        raise ConflictError("An account with this email already exists.")

    user = User(
        id=str(uuid.uuid4()),
        name=payload.name.strip(),
        email=payload.email,
        hashed_password=hash_password(payload.password),
        is_eval_user=False,
    )
    profile = UserProfile(
        id=str(uuid.uuid4()),
        user_id=user.id,
        address=payload.address.strip(),
        city=payload.city,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.default_budget,
        address_lat=payload.address_lat,
        address_lng=payload.address_lng,
    )
    user.profile = profile
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, extra_claims={"email": user.email, "is_eval": False})
    return AuthTokenResponse(access_token=token, user=_to_user_response(user))


def login_user(db: Session, payload: LoginRequest) -> AuthTokenResponse:
    stmt = select(User).options(joinedload(User.profile)).where(User.email == payload.email)
    user = db.scalars(stmt).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AuthenticationError("Invalid email or password.")
    token = create_access_token(user.id, extra_claims={"email": user.email, "is_eval": user.is_eval_user})
    return AuthTokenResponse(access_token=token, user=_to_user_response(user))


def update_profile(db: Session, user: User, payload: ProfileUpdateRequest) -> UserResponse:
    profile = user.profile
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.address is not None:
        profile.address = payload.address.strip()
    if payload.city is not None:
        profile.city = payload.city
    if payload.diet is not None:
        profile.diet = payload.diet
    if payload.allergens is not None:
        profile.allergens = payload.allergens
    if payload.default_budget is not None:
        profile.default_budget = payload.default_budget
    if payload.address_lat is not None:
        profile.address_lat = payload.address_lat
    if payload.address_lng is not None:
        profile.address_lng = payload.address_lng

    db.commit()
    db.refresh(user)
    db.refresh(profile)
    return _to_user_response(user)


def create_eval_user_and_token(db: Session, payload: EvalTokenRequest) -> EvalTokenResponse:
    """Create a fresh isolated test user with the specified profile and return a Bearer JWT."""
    settings = get_settings()
    user_id = str(uuid.uuid4())
    short_tag = secrets.token_hex(6)
    email = f"eval-{short_tag}@twiggy.local"
    random_secret = secrets.token_urlsafe(24)

    default_address = payload.address or f"City Center Test Address, {payload.city}"
    lat = payload.address_lat
    lng = payload.address_lng
    if (lat is None or lng is None) and payload.city in CITY_DEFAULT_COORDS:
        # Leave lat/lng explicit only when caller supplied them so ETA transparently flags city fallback
        pass

    user = User(
        id=user_id,
        name=f"Eval User ({short_tag})",
        email=email,
        hashed_password=hash_password(random_secret),
        is_eval_user=True,
    )
    profile = UserProfile(
        id=str(uuid.uuid4()),
        user_id=user_id,
        address=default_address,
        city=payload.city,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.budget,
        address_lat=lat,
        address_lng=lng,
    )
    user.profile = profile
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user.id,
        extra_claims={
            "email": user.email,
            "is_eval": True,
            "city": profile.city,
            "diet": profile.diet,
        },
    )
    return EvalTokenResponse(
        token=token,
        user_id=user.id,
        profile=UserProfileResponse(
            user_id=profile.user_id,
            address=profile.address,
            city=profile.city,
            diet=profile.diet,
            allergens=list(profile.allergens or []),
            default_budget=profile.default_budget,
            address_lat=profile.address_lat,
            address_lng=profile.address_lng,
            updated_at=profile.updated_at,
        ),
        mcp_endpoint=f"{settings.public_base_url.rstrip('/')}/mcp",
    )
