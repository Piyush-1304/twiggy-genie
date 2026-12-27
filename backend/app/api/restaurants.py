from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import get_optional_user
from app.models.user import User
from app.schemas.catalog import DishResponse, RestaurantDetailResponse, RestaurantListResponse
from app.services import catalog_service

router = APIRouter(prefix="/api", tags=["Restaurants & Menu"])


@router.get("/restaurants", response_model=RestaurantListResponse)
def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    budget: float | None = Query(default=None, gt=0),
    allergens: str | None = Query(default=None, description="Comma- or semicolon-separated allergens to exclude"),
    minimum_rating: float | None = Query(default=None, ge=0, le=5),
    maximum_eta: int | None = Query(default=None, gt=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    price_band: int | None = Query(default=None, ge=1, le=4, description="Maximum price band (1=budget to 4=fine dining)"),
    only_open: bool = False,
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=120),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    allergen_list = [a.strip() for a in allergens.replace(";", ",").split(",") if a.strip()] if allergens else None
    return catalog_service.search_restaurants(
        db,
        user=user,
        city=city,
        cuisine=cuisine,
        diet=diet,
        budget=budget,
        allergens=allergen_list,
        minimum_rating=minimum_rating,
        maximum_eta=maximum_eta,
        min_spice=min_spice,
        max_spice=max_spice,
        price_band=price_band,
        only_open=only_open,
        query=q,
        limit=limit,
    )


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantDetailResponse)
def get_restaurant(
    restaurant_id: str,
    diet: str | None = None,
    allergens: str | None = None,
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_price: float | None = Query(default=None, gt=0),
    only_compatible: bool = False,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    allergen_list = [a.strip() for a in allergens.replace(";", ",").split(",") if a.strip()] if allergens else None
    return catalog_service.get_restaurant_menu(
        db,
        restaurant_id=restaurant_id,
        user=user,
        diet=diet,
        allergens=allergen_list,
        min_spice=min_spice,
        max_spice=max_spice,
        max_price=max_price,
        only_compatible=only_compatible,
    )


@router.get("/restaurants/{restaurant_id}/menu", response_model=RestaurantDetailResponse)
def get_menu(
    restaurant_id: str,
    diet: str | None = None,
    allergens: str | None = None,
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_price: float | None = Query(default=None, gt=0),
    only_compatible: bool = False,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return get_restaurant(
        restaurant_id=restaurant_id,
        diet=diet,
        allergens=allergens,
        min_spice=min_spice,
        max_spice=max_spice,
        max_price=max_price,
        only_compatible=only_compatible,
        user=user,
        db=db,
    )


@router.get("/dishes/{dish_id}", response_model=DishResponse)
def get_dish(
    dish_id: str,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return catalog_service.get_dish(db, dish_id=dish_id, user=user)
