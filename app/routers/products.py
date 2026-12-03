from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.models import Category, Product, Profile
from app.auth import require_admin

router = APIRouter(prefix="/api", tags=["Products & Categories"])


class CategoryCreate(BaseModel):
    name: str
    slug: str


class ProductCreate(BaseModel):
    category_id: Optional[str] = None
    name: str
    sku: Optional[str] = None
    description: Optional[str] = None
    price: float
    stock: int = 0
    image_urls: List[str] = []
    tags: List[str] = []


class ProductUpdate(BaseModel):
    category_id: Optional[str] = None
    name: Optional[str] = None
    sku: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    stock: Optional[int] = None
    image_urls: Optional[List[str]] = None
    tags: Optional[List[str]] = None


# --- Categories ---
@router.get("/categories", response_model=List[Category])
def list_categories(session: Session = Depends(get_session)):
    return session.exec(select(Category)).all()


@router.post("/categories", response_model=Category, status_code=status.HTTP_201_CREATED)
def create_category(
    req: CategoryCreate,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    category = Category(name=req.name, slug=req.slug)
    session.add(category)
    session.commit()
    session.refresh(category)
    return category


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: str,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    category = session.exec(select(Category).where(Category.id == category_id)).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    session.delete(category)
    session.commit()


# --- Products ---
@router.get("/products", response_model=List[Product])
def list_products(
    category_id: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
):
    query = select(Product)
    if category_id:
        query = query.where(Product.category_id == category_id)
    if search:
        query = query.where(Product.name.contains(search))
    return session.exec(query).all()


@router.get("/products/{product_id}", response_model=Product)
def get_product(product_id: str, session: Session = Depends(get_session)):
    product = session.exec(select(Product).where(Product.id == product_id)).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("/products", response_model=Product, status_code=status.HTTP_201_CREATED)
def create_product(
    req: ProductCreate,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    product = Product(**req.model_dump())
    session.add(product)
    session.commit()
    session.refresh(product)
    return product


@router.put("/products/{product_id}", response_model=Product)
def update_product(
    product_id: str,
    req: ProductUpdate,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    product = session.exec(select(Product).where(Product.id == product_id)).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    update_data = req.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(product, key, value)

    session.add(product)
    session.commit()
    session.refresh(product)
    return product


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: str,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    product = session.exec(select(Product).where(Product.id == product_id)).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    session.delete(product)
    session.commit()
