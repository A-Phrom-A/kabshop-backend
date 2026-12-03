from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Profile, RoleChangeRequest
from app.auth import require_admin

router = APIRouter(prefix="/api/users", tags=["Users & Roles"])


class UserPublic(BaseModel):
    id: str
    email: str
    full_name: Optional[str] = None
    role: str
    avatar_url: Optional[str] = None


class RoleUpdate(BaseModel):
    role: Literal["guest", "user", "admin", "owner"]


def _count_admins(session: Session) -> int:
    return len(session.exec(select(Profile).where(Profile.role == "admin")).all())


@router.get("", response_model=List[UserPublic])
def list_users(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    """ดูรายชื่อผู้ใช้ทั้งหมดในระบบ (เฉพาะ Admin)"""
    return session.exec(select(Profile)).all()


@router.get("/role-requests", response_model=List[RoleChangeRequest])
def list_role_requests(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    """ดูคำขอเปลี่ยนสิทธิ์ทั้งหมด (เฉพาะ Admin)"""
    return session.exec(select(RoleChangeRequest)).all()


@router.patch("/{user_id}/role")
def request_role_change(
    user_id: str,
    req: RoleUpdate,
    session: Session = Depends(get_session),
    current_admin: Profile = Depends(require_admin),
):
    """
    ขอเปลี่ยนสิทธิ์ผู้ใช้ (Multi-Admin Approval):
    - ถ้าลดสิทธิ์เหลือ Admin 0 คน -> ห้ามทำ (ต้องมอบสิทธิ์ให้คนอื่นก่อน)
    - ต้องมี Admin ยืนยันอย่างน้อย 3 คน (หรือทั้งหมดที่มี ถ้าน้อยกว่า 3 คน)
    """
    target = session.exec(select(Profile).where(Profile.id == user_id)).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    total_admins = _count_admins(session)

    # ป้องกันไม่ให้ Admin คนสุดท้ายถูกลดสิทธิ์
    if target.role == "admin" and req.role == "user" and total_admins <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot demote the last remaining admin. Grant admin role to another user first.",
        )

    required = min(3, total_admins)

    # ถ้ามี Admin คนเดียวและกำลังมอบสิทธิ์ให้คนอื่น -> อนุมัติทันที
    if required <= 1:
        target.role = req.role
        session.add(target)
        session.commit()
        session.refresh(target)
        return {
            "status": "executed",
            "message": "Role updated immediately (single admin).",
            "user": UserPublic.model_validate(target, from_attributes=True),
        }

    # สร้างคำขออนุมัติ (ผู้ขอถือเป็นเสียงที่ 1)
    change_req = RoleChangeRequest(
        target_user_id=target.id,
        new_role=req.role,
        requested_by=current_admin.id,
        approvals=[current_admin.id],
        required_approvals=required,
        status="pending",
    )
    session.add(change_req)
    session.commit()
    session.refresh(change_req)
    return {
        "status": "pending",
        "message": f"Role change request created. Needs {required} admin approvals (1/{required}).",
        "request": change_req,
    }


@router.post("/role-requests/{request_id}/approve")
def approve_role_change(
    request_id: str,
    session: Session = Depends(get_session),
    current_admin: Profile = Depends(require_admin),
):
    """Admin กดยืนยันคำขอเปลี่ยนสิทธิ์"""
    change_req = session.exec(
        select(RoleChangeRequest).where(RoleChangeRequest.id == request_id)
    ).first()
    if not change_req:
        raise HTTPException(status_code=404, detail="Role change request not found")

    if change_req.status == "executed":
        return {"status": "executed", "message": "Already executed.", "request": change_req}

    approvals = list(change_req.approvals or [])
    if current_admin.id not in approvals:
        approvals.append(current_admin.id)
        change_req.approvals = approvals

    if len(approvals) >= change_req.required_approvals:
        target = session.exec(
            select(Profile).where(Profile.id == change_req.target_user_id)
        ).first()
        if not target:
            raise HTTPException(status_code=404, detail="Target user not found")

        total_admins = _count_admins(session)
        if target.role == "admin" and change_req.new_role == "user" and total_admins <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote the last remaining admin. Grant admin role to another user first.",
            )

        target.role = change_req.new_role
        change_req.status = "executed"
        session.add(target)

    session.add(change_req)
    session.commit()
    session.refresh(change_req)
    return {
        "status": change_req.status,
        "approvals": f"{len(change_req.approvals)}/{change_req.required_approvals}",
        "request": change_req,
    }
