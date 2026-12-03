from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Profile
from app.auth import require_admin

router = APIRouter(prefix="/api/users", tags=["Users & Roles"])


class UserPublic(BaseModel):
    id: str
    email: str
    full_name: Optional[str] = None
    role: str
    avatar_url: Optional[str] = None


class RoleUpdate(BaseModel):
    role: Literal["user", "admin"]


@router.get("", response_model=List[UserPublic])
def list_users(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    """ดูรายชื่อผู้ใช้ทั้งหมดในระบบ (เฉพาะ Admin)"""
    return session.exec(select(Profile)).all()


@router.patch("/{user_id}/role", response_model=UserPublic)
def update_user_role(
    user_id: str,
    req: RoleUpdate,
    session: Session = Depends(get_session),
    current_admin: Profile = Depends(require_admin),
):
    """เปลี่ยนสิทธิ์ผู้ใช้เป็น admin หรือ user (เฉพาะ Admin)"""
    if user_id == current_admin.id and req.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot revoke your own admin role",
        )

    user = session.exec(select(Profile).where(Profile.id == user_id)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.role = req.role
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
