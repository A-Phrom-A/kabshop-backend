from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Order, Profile, SecurityLog
from app.auth import require_owner

router = APIRouter(prefix="/api/owner", tags=["Owner Exclusive"])


class SecurityLogCreate(BaseModel):
    path: str
    user_email: Optional[str] = None
    reason: str


@router.post("/security/audit-log")
def create_security_log(
    req: SecurityLogCreate,
    request: Request,
    session: Session = Depends(get_session),
):
    """แอบบันทึก Log เมื่อมีคนพยายามเข้าถึง path ลับโดยตรง"""
    log = SecurityLog(
        path=req.path,
        user_email=req.user_email,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        reason=req.reason,
    )
    session.add(log)
    session.commit()
    return {"status": "logged"}


@router.get("/security/audit-logs", response_model=List[SecurityLog])
def list_security_logs(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_owner),
):
    """ดูประวัติการพยายามเข้าถึง path ลับ (เฉพาะ Owner)"""
    return session.exec(select(SecurityLog)).all()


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
