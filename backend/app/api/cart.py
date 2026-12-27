from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.cart import AddCartItemRequest, CartResponse, UpdateCartItemRequest
from app.services import cart_service

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.get("", response_model=CartResponse)
def view_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return cart_service.build_cart_response(db, user)


@router.post("/items", response_model=CartResponse)
def add_item(
    payload: AddCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return cart_service.add_item_to_cart(
        db,
        user=user,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        mode=payload.mode,
        clear_previous_restaurant=payload.clear_previous_restaurant,
    )


@router.patch("/items/{item_id}", response_model=CartResponse)
def update_item(
    item_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return cart_service.update_cart_item_quantity(
        db, user=user, item_id=item_id, quantity=payload.quantity
    )


@router.delete("/items/{item_id}", response_model=CartResponse)
def remove_item(
    item_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return cart_service.remove_cart_item(db, user=user, item_id=item_id)


@router.delete("", response_model=CartResponse)
def clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return cart_service.clear_cart(db, user=user)
