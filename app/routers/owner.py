from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Order, Profile
from app.auth import require_owner

router = APIRouter(prefix="/api/owner", tags=["Owner Exclusive"])


class OrderTotalOverride(BaseModel):
    total: float


@router.get("/analytics")
def owner_analytics(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_owner),
):
    """ข้อมูลสรุปยอดขายและรายได้ลับเฉพาะเจ้าของกิจการ (Admin ทั่วไปเข้าไม่ได้)"""
    orders = session.exec(select(Order)).all()
    total_revenue = sum(o.total for o in orders if o.status != "cancelled")
    return {
        "total_orders": len(orders),
        "total_revenue": total_revenue,
        "paid_orders": len([o for o in orders if o.status == "paid"]),
    }


@router.patch("/orders/{order_id}/total", response_model=Order)
def override_order_total(
    order_id: str,
    req: OrderTotalOverride,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_owner),
):
    """แก้ไขยอดซื้อขาย/ให้ส่วนลดพิเศษสำหรับลูกค้าบางส่วนเป็นการส่วนตัว (เฉพาะ Owner)"""
    order = session.exec(select(Order).where(Order.id == order_id)).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order.total = req.total
    session.add(order)
    session.commit()
    session.refresh(order)
    return order
