from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.services.safety import normalize_allergens, normalize_city, normalize_diet

DietLiteral = Literal["veg", "jain", "eggetarian", "nonveg"]


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    address: str
    city: str
    diet: DietLiteral
    allergens: list[str]
    default_budget: float | None = None
    address_lat: float | None = None
    address_lng: float | None = None
    updated_at: datetime | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    is_eval_user: bool
    profile: UserProfileResponse


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    address: str = Field(default="", max_length=500)
    city: str = Field(default="Bengaluru")
    diet: str = Field(default="veg")
    allergens: list[str] = Field(default_factory=list)
    default_budget: float | None = Field(default=None, gt=0)
    address_lat: float | None = Field(default=None, ge=-90, le=90)
    address_lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("email")
    @classmethod
    def validate_email_simple(cls, v: str) -> str:
        val = v.strip().lower()
        if "@" not in val or "." not in val.split("@", 1)[-1]:
            raise ValueError("Invalid email address.")
        return val

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        return normalize_diet(v).value

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: str) -> str:
        return normalize_city(v)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergens(v)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: float | None = Field(default=None, gt=0)
    address_lat: float | None = Field(default=None, ge=-90, le=90)
    address_lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str | None) -> str | None:
        return normalize_diet(v).value if v is not None else None

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: str | None) -> str | None:
        return normalize_city(v) if v is not None else None

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str] | None) -> list[str] | None:
        return normalize_allergens(v) if v is not None else None


class EvalTokenRequest(BaseModel):
    """Request body for POST /api/eval/token used by automated evaluators."""

    diet: str = Field(default="veg", description="One of: veg, jain, eggetarian, nonveg")
    allergens: list[str] = Field(default_factory=list, description="Allergens to exclude")
    city: str = Field(default="Bengaluru", description="One of the 6 supported cities")
    budget: float | None = Field(default=None, gt=0, description="Optional default budget in INR")
    address: str | None = Field(default=None, max_length=500)
    address_lat: float | None = Field(default=None, ge=-90, le=90)
    address_lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        return normalize_diet(v).value

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: str) -> str:
        return normalize_city(v)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergens(v)


class EvalTokenResponse(BaseModel):
    token: str
    token_type: str = "bearer"
    user_id: str
    profile: UserProfileResponse
    mcp_endpoint: str
