from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.cart import CartItemResponse, CartRestaurantInfo


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    expires_at: datetime
    restaurant: CartRestaurantInfo
    items: list[CartItemResponse]
    subtotal: float
    total: float
    currency: str = "INR"
    distance_km: float
    eta_minutes: int
    delivery_address: str
    delivery_city: str
    used_default_city_coords: bool
    location_note: str | None = None
    budget: float | None = None
    exceeds_budget: bool = False
    overage_amount: float = 0.0
    requires_high_value_reconfirm: bool = False
    high_value_threshold: float = 2000.0
    high_value_warning: str | None = None
    constraints_verified: list[str] = Field(default_factory=list)
    cross_contamination_disclaimer: str
    status: str = "PREVIEW_ONLY"
    message: str


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=4, max_length=64)
    confirm_high_value: bool = Field(
        default=False,
        description="Must be explicitly true when total exceeds ₹2,000.",
    )


class OrderItemResponse(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    line_total: float
    veg_type: str
    jain_friendly: bool
    allergens: list[str]


class OrderStatusEvent(BaseModel):
    status: str
    at: str
    note: str = ""


class OrderResponse(BaseModel):
    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    restaurant_city: str
    confirmation_id: str | None = None
    status: str
    subtotal_amount: float
    total_amount: float
    currency: str = "INR"
    eta_minutes: int
    distance_km: float
    delivery_address: str
    delivery_city: str
    used_default_city_coords: bool
    can_cancel: bool
    next_status: str | None = None
    items: list[OrderItemResponse]
    status_history: list[OrderStatusEvent]
    placed_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None = None
    cross_contamination_disclaimer: str


class OrderListResponse(BaseModel):
    total: int
    items: list[OrderResponse]
