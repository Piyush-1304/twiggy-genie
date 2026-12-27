from pydantic import BaseModel, Field


class AddCartItemRequest(BaseModel):
    dish_id: str = Field(..., min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    mode: str = Field(default="increment", pattern="^(increment|set)$")
    clear_previous_restaurant: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=1, le=50)


class CartItemResponse(BaseModel):
    id: str
    dish_id: str
    dish_name: str
    restaurant_id: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    quantity: int
    unit_price: float
    price_snapshot: float
    price_changed: bool = False
    line_total: float
    prep_minutes: int


class CartRestaurantInfo(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    is_open: bool
    open_hours: str
    within_open_hours: bool
    accepting_orders: bool
    rating: float


class CartResponse(BaseModel):
    cart_id: str
    user_id: str
    restaurant: CartRestaurantInfo | None = None
    items: list[CartItemResponse] = Field(default_factory=list)
    item_count: int = 0
    subtotal: float = 0.0
    total: float = 0.0
    distance_km: float | None = None
    estimated_eta_minutes: int | None = None
    used_default_city_coords: bool = False
    location_note: str | None = None
    warnings: list[str] = Field(default_factory=list)
    cross_contamination_disclaimer: str
