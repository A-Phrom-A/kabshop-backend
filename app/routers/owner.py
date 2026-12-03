import os
from datetime import datetime, timezone
from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Order, Profile, SecurityLog, BlockedEntity, BlockActionRequest
from app.auth import require_owner, require_admin

router = APIRouter(prefix="/api/owner", tags=["Owner Exclusive"])

OWNER_PASSCODE = os.getenv("OWNER_PASSCODE", "654321")


class SecurityLogCreate(BaseModel):
    path: str
    user_email: Optional[str] = None
    reason: str


class PasscodeVerifyRequest(BaseModel):
    passcode: str


class BlockActionCreate(BaseModel):
    blocked_entity_id: str
    action: Literal["unblock", "block"]
    target_fields: List[Literal["ip_address", "user_email", "user_id", "user_agent"]] = [
        "ip_address",
        "user_email",
        "user_id",
        "user_agent",
    ]


class OrderTotalOverride(BaseModel):
    total: float


def _find_matching_block(
    session: Session, ip: Optional[str], user_id: str, email: str, ua: Optional[str]
) -> Optional[BlockedEntity]:
    entities = session.exec(select(BlockedEntity)).all()
    for ent in entities:
        if (
            (ip and ent.ip_address == ip)
            or (ent.user_id == user_id)
            or (ent.user_email == email)
            or (ua and ent.user_agent == ua)
        ):
            return ent
    return None


@router.post("/verify-passcode")
def verify_owner_passcode(
    req: PasscodeVerifyRequest,
    request: Request,
    session: Session = Depends(get_session),
    current_owner: Profile = Depends(require_owner),
):
    """
    ตรวจสอบรหัสผ่านชุดที่ 2 (654321) สำหรับเข้าหน้า Owner
    - ผิดครบ 3 ครั้ง -> Block IP, user_id, email, user_agent ทันที
    """
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    entity = _find_matching_block(session, ip, current_owner.id, current_owner.email, ua)
    if entity and entity.is_blocked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="บัญชีและอุปกรณ์ของคุณถูกระงับชั่วคราว กรุณาติดต่อ Admin เพื่อดำเนินการปลดล็อก",
        )

    if req.passcode == OWNER_PASSCODE:
        if entity:
            entity.failed_attempts = 0
            session.add(entity)
            session.commit()
        return {"verified": True, "message": "Passcode verified"}

    # Wrong passcode
    if not entity:
        entity = BlockedEntity(
            ip_address=ip,
            user_id=current_owner.id,
            user_email=current_owner.email,
            user_agent=ua,
            failed_attempts=1,
            is_blocked=False,
        )
    else:
        entity.failed_attempts += 1
        entity.ip_address = entity.ip_address or ip
        entity.user_agent = entity.user_agent or ua

    if entity.failed_attempts >= 3:
        entity.is_blocked = True
        entity.blocked_at = datetime.now(timezone.utc)
        session.add(
            SecurityLog(
                path="/owner",
                user_email=current_owner.email,
                ip_address=ip,
                user_agent=ua,
                reason="Auto-blocked after 3 failed secondary passcode attempts",
            )
        )

    session.add(entity)
    session.commit()
    session.refresh(entity)

    if entity.is_blocked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="กรอกรหัสผิดครบ 3 ครั้ง ระบบได้ทำการ Block IP และข้อมูลที่เกี่ยวข้องทั้งหมดแล้ว กรุณาติดต่อ Admin",
        )

    remaining = 3 - entity.failed_attempts
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=f"รหัสผ่านไม่ถูกต้อง (เหลือโอกาสอีก {remaining} ครั้ง)",
    )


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


@router.get("/security/blocked", response_model=List[BlockedEntity])
def list_blocked_entities(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    """ดูรายการ IP/บัญชีที่ถูก Block (Admin / Owner)"""
    return session.exec(select(BlockedEntity)).all()


@router.post("/security/block-requests")
def create_block_action_request(
    req: BlockActionCreate,
    session: Session = Depends(get_session),
    current_admin: Profile = Depends(require_admin),
):
    """
    ขอปลดล็อกหรือ Block เฉพาะเจาะจง (ใช้หลักการ Quorum: ต้องมี Admin ยืนยันอย่างน้อย 3 คน หรือทั้งหมดที่มี)
    """
    entity = session.exec(
        select(BlockedEntity).where(BlockedEntity.id == req.blocked_entity_id)
    ).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Blocked entity not found")

    total_admins = len(session.exec(select(Profile).where(Profile.role == "admin")).all())
    required = max(1, min(3, total_admins))

    action_req = BlockActionRequest(
        blocked_entity_id=entity.id,
        action=req.action,
        target_fields=req.target_fields,
        requested_by=current_admin.id,
        approvals=[current_admin.id],
        required_approvals=required,
        status="pending",
    )

    if required <= 1:
        _execute_block_action(entity, action_req)
        session.add(entity)

    session.add(action_req)
    session.commit()
    session.refresh(action_req)
    return {
        "status": action_req.status,
        "approvals": f"{len(action_req.approvals)}/{action_req.required_approvals}",
        "request": action_req,
    }


@router.post("/security/block-requests/{request_id}/approve")
def approve_block_action_request(
    request_id: str,
    session: Session = Depends(get_session),
    current_admin: Profile = Depends(require_admin),
):
    """Admin กดยืนยันคำขอปลดล็อก/Block"""
    action_req = session.exec(
        select(BlockActionRequest).where(BlockActionRequest.id == request_id)
    ).first()
    if not action_req:
        raise HTTPException(status_code=404, detail="Block action request not found")

    if action_req.status == "executed":
        return {"status": "executed", "request": action_req}

    approvals = list(action_req.approvals or [])
    if current_admin.id not in approvals:
        approvals.append(current_admin.id)
        action_req.approvals = approvals

    if len(approvals) >= action_req.required_approvals:
        entity = session.exec(
            select(BlockedEntity).where(BlockedEntity.id == action_req.blocked_entity_id)
        ).first()
        if entity:
            _execute_block_action(entity, action_req)
            session.add(entity)

    session.add(action_req)
    session.commit()
    session.refresh(action_req)
    return {
        "status": action_req.status,
        "approvals": f"{len(action_req.approvals)}/{action_req.required_approvals}",
        "request": action_req,
    }


def _execute_block_action(entity: BlockedEntity, action_req: BlockActionRequest):
    if action_req.action == "unblock":
        for field in action_req.target_fields:
            if hasattr(entity, field):
                setattr(entity, field, None)
        if not any([entity.ip_address, entity.user_id, entity.user_email, entity.user_agent]):
            entity.is_blocked = False
            entity.failed_attempts = 0
    else:
        entity.is_blocked = True
    action_req.status = "executed"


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
