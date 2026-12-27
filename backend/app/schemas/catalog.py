from pydantic import BaseModel, ConfigDict, Field


class DishResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: float
    prep_minutes: int
    rating: float
    estimated_eta_minutes: int | None = None
    is_compatible: bool = True
    incompatibility_reasons: list[str] = Field(default_factory=list)


class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    potential_prompt_injection: bool = False
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    within_open_hours: bool = True
    accepting_orders: bool = True
    price_band: int
    distance_km: float | None = None
    estimated_eta_minutes: int | None = None
    used_default_city_coords: bool = False
    min_dish_price: float | None = None
    max_dish_price: float | None = None
    compatible_dish_count: int = 0
    matching_dishes: list[DishResponse] = Field(default_factory=list)


class RestaurantDetailResponse(RestaurantSummary):
    dishes: list[DishResponse] = Field(default_factory=list)
    data_trust_notice: str
    cross_contamination_disclaimer: str


class RestaurantListResponse(BaseModel):
    total: int
    items: list[RestaurantSummary]
    used_default_city_coords: bool = False
    location_note: str | None = None
