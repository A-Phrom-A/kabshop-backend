from sqlmodel import Session, select
from app.database import engine, create_db_and_tables
from app.models import Profile, Category, Product
from app.auth import hash_password

DEMO_USERS = [
    ("owner@kabshop.com", "123456", "เจ้าของร้าน (Owner)", "owner"),
    ("admin@kabshop.com", "123456", "แอดมิน (Admin)", "admin"),
    ("user@kabshop.com", "123456", "ลูกค้าทั่วไป (User)", "user"),
    ("guest@kabshop.com", "123456", "ผู้เยี่ยมชม (Guest)", "guest"),
]

DEMO_PRODUCTS = [
    ("ปากกาเจลพรีเมียม", "ปากกาเขียนลื่น เส้นคม แห้งไว เหมาะสำหรับจดเลคเชอร์", 45.0, 120, ["Premium", "Value for Money"]),
    ("สมุดโน้ตปกแข็ง A5", "กระดาษถนอมสายตา 80 แกรม 120 แผ่น", 120.0, 50, ["Education", "Creative"]),
    ("ชุดสีไม้ 24 สี", "สีสด ระบายนุ่ม ไม่หักง่าย", 199.0, 35, ["Creative", "Cheap & Good"]),
    ("ยางลบไร้ฝุ่น", "ลบสะอาด ไม่ทำลายเนื้อกระดาษ", 15.0, 200, ["Cheap & Good"]),
]


def seed():
    create_db_and_tables()
    with Session(engine) as session:
        for email, password, full_name, role in DEMO_USERS:
            existing = session.exec(select(Profile).where(Profile.email == email)).first()
            if not existing:
                session.add(
                    Profile(
                        email=email,
                        hashed_password=hash_password(password),
                        full_name=full_name,
                        role=role,
                    )
                )

        cat = session.exec(select(Category).where(Category.slug == "stationery")).first()
        if not cat:
            cat = Category(name="Stationery", slug="stationery")
            session.add(cat)
            session.commit()
            session.refresh(cat)

        for name, desc, price, stock, tags in DEMO_PRODUCTS:
            existing_p = session.exec(select(Product).where(Product.name == name)).first()
            if not existing_p:
                session.add(
                    Product(
                        category_id=cat.id,
                        name=name,
                        description=desc,
                        price=price,
                        stock=stock,
                        tags=tags,
                    )
                )

        session.commit()
    print("Seeded 4 demo accounts and sample products successfully!")


if __name__ == "__main__":
    seed()
