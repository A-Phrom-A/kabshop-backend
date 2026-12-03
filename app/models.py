from datetime import datetime, timezone
from typing import Optional, List
from uuid import uuid4
from sqlmodel import SQLModel, Field, Relationship, Column, JSON


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid4())


class Profile(SQLModel, table=True):
    __tablename__ = "profiles"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str
    full_name: Optional[str] = None
    role: str = Field(default="user")  # "user" | "admin"
    avatar_url: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class Category(SQLModel, table=True):
    __tablename__ = "categories"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    name: str = Field(unique=True, index=True)
    slug: str = Field(unique=True, index=True)

    products: List["Product"] = Relationship(back_populates="category")


class Product(SQLModel, table=True):
    __tablename__ = "products"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    category_id: Optional[str] = Field(default=None, foreign_key="categories.id")
    name: str = Field(index=True)
    sku: Optional[str] = Field(default=None, index=True)
    description: Optional[str] = None
    price: float = Field(default=0.0)
    stock: int = Field(default=0)
    image_urls: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    tags: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utc_now)

    category: Optional[Category] = Relationship(back_populates="products")


class Order(SQLModel, table=True):
    __tablename__ = "orders"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: str = Field(foreign_key="profiles.id", index=True)
    status: str = Field(default="pending")  # pending | paid | shipped | delivered | cancelled
    total: float = Field(default=0.0)
    tracking_number: Optional[str] = None
    payment_proof_url: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)

    items: List["OrderItem"] = Relationship(back_populates="order")


class OrderItem(SQLModel, table=True):
    __tablename__ = "order_items"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    order_id: str = Field(foreign_key="orders.id", index=True)
    product_id: str = Field(foreign_key="products.id")
    quantity: int = Field(default=1)
    price: float = Field(default=0.0)

    order: Optional[Order] = Relationship(back_populates="items")


class ChatRoom(SQLModel, table=True):
    __tablename__ = "chat_rooms"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: Optional[str] = Field(default=None, foreign_key="profiles.id")
    room_type: str = Field(default="ai_recommender")  # ai_recommender | admin_support
    created_at: datetime = Field(default_factory=utc_now)


class ChatMessage(SQLModel, table=True):
    __tablename__ = "chat_messages"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    room_id: str = Field(foreign_key="chat_rooms.id", index=True)
    sender_id: Optional[str] = None
    role: str = Field(default="user")  # user | assistant | admin
    content: str
    created_at: datetime = Field(default_factory=utc_now)


class RoleChangeRequest(SQLModel, table=True):
    __tablename__ = "role_change_requests"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    target_user_id: str = Field(foreign_key="profiles.id", index=True)
    new_role: str  # "user" | "admin"
    requested_by: str = Field(foreign_key="profiles.id")
    approvals: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    required_approvals: int = Field(default=1)
    status: str = Field(default="pending")  # pending | executed
    created_at: datetime = Field(default_factory=utc_now)


class SecurityLog(SQLModel, table=True):
    __tablename__ = "security_logs"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    path: str
    user_email: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    reason: str
    created_at: datetime = Field(default_factory=utc_now)


class BlockedEntity(SQLModel, table=True):
    __tablename__ = "blocked_entities"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    ip_address: Optional[str] = Field(default=None, index=True)
    user_id: Optional[str] = Field(default=None, index=True)
    user_email: Optional[str] = Field(default=None, index=True)
    user_agent: Optional[str] = None
    failed_attempts: int = Field(default=0)
    is_blocked: bool = Field(default=False)
    blocked_at: Optional[datetime] = None


class BlockActionRequest(SQLModel, table=True):
    __tablename__ = "block_action_requests"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    blocked_entity_id: str = Field(foreign_key="blocked_entities.id", index=True)
    action: str  # "unblock" | "block"
    target_fields: List[str] = Field(default_factory=list, sa_column=Column(JSON))  # ["ip_address", "user_email", "user_id", "user_agent"]
    requested_by: str = Field(foreign_key="profiles.id")
    approvals: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    required_approvals: int = Field(default=1)
    status: str = Field(default="pending")  # pending | executed
    created_at: datetime = Field(default_factory=utc_now)
