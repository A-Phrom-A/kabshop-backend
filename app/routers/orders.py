from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Order, OrderItem, Product, Profile
from app.auth import get_current_user, require_admin, require_user

router = APIRouter(prefix="/api/orders", tags=["Orders"])


class OrderItemInput(BaseModel):
    product_id: str
    quantity: int


class OrderCreate(BaseModel):
    items: List[OrderItemInput]
    payment_proof_url: Optional[str] = None


class OrderStatusUpdate(BaseModel):
    status: str
    tracking_number: Optional[str] = None


@router.post("", response_model=Order, status_code=status.HTTP_201_CREATED)
def create_order(
    req: OrderCreate,
    session: Session = Depends(get_session),
    current_user: Profile = Depends(require_user),
):
    if not req.items:
        raise HTTPException(status_code=400, detail="Order must contain at least one item")

    total = 0.0
    order_items: List[OrderItem] = []

    for item_in in req.items:
        product = session.exec(select(Product).where(Product.id == item_in.product_id)).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found")
        if product.stock < item_in.quantity:
            raise HTTPException(status_code=400, detail=f"Insufficient stock for {product.name}")

        product.stock -= item_in.quantity
        session.add(product)

        line_total = product.price * item_in.quantity
        total += line_total
        order_items.append(
            OrderItem(product_id=product.id, quantity=item_in.quantity, price=product.price)
        )

    order = Order(
        user_id=current_user.id,
        total=total,
        payment_proof_url=req.payment_proof_url,
    )
    session.add(order)
    session.commit()
    session.refresh(order)

    for oi in order_items:
        oi.order_id = order.id
        session.add(oi)
    session.commit()
    session.refresh(order)
    return order


@router.get("", response_model=List[Order])
def list_orders(
    session: Session = Depends(get_session),
    current_user: Profile = Depends(get_current_user),
):
    if current_user.role == "admin":
        return session.exec(select(Order)).all()
    return session.exec(select(Order).where(Order.user_id == current_user.id)).all()


@router.get("/{order_id}", response_model=Order)
def get_order(
    order_id: str,
    session: Session = Depends(get_session),
    current_user: Profile = Depends(get_current_user),
):
    order = session.exec(select(Order).where(Order.id == order_id)).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if current_user.role != "admin" and order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this order")
    return order


@router.patch("/{order_id}/status", response_model=Order)
def update_order_status(
    order_id: str,
    req: OrderStatusUpdate,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    order = session.exec(select(Order).where(Order.id == order_id)).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order.status = req.status
    if req.tracking_number is not None:
        order.tracking_number = req.tracking_number
    session.add(order)
    session.commit()
    session.refresh(order)
    return order
