from datetime import datetime, timedelta, timezone
from sqlmodel import Session, select
from app.database import engine, create_db_and_tables
from app.models import Profile, Category, Product, Order, OrderItem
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

        # Seed sample orders if none exist
        if not session.exec(select(Order)).first():
            user = session.exec(select(Profile).where(Profile.email == "user@kabshop.com")).first()
            prods = session.exec(select(Product)).all()
            if user and prods:
                demo_orders = [
                    ("paid", 1200.0, "TH-10001", 0),
                    ("shipped", 680.0, "TH-10002", 0),
                    ("pending", 420.0, None, 0),
                    ("paid", 950.0, "TH-10003", 2),
                    ("shipped", 1450.0, "TH-10004", 4),
                    ("paid", 780.0, "TH-10005", 6),
                    ("shipped", 1120.0, "TH-10006", 8),
                    ("paid", 640.0, "TH-10007", 10),
                    ("shipped", 1890.0, "TH-10008", 13),
                    ("paid", 520.0, "TH-10009", 15),
                    ("shipped", 1340.0, "TH-10010", 18),
                    ("paid", 890.0, "TH-10011", 21),
                    ("shipped", 1600.0, "TH-10012", 24),
                    ("paid", 720.0, "TH-10013", 27),
                    ("shipped", 1100.0, "TH-10014", 29),
                ]
                now = datetime.now(timezone.utc)
                for st, tot, track, days_ago in demo_orders:
                    o = Order(
                        user_id=user.id,
                        status=st,
                        total=tot,
                        tracking_number=track,
                        created_at=now - timedelta(days=days_ago),
                    )
                    session.add(o)
                    session.commit()
                    session.refresh(o)
                    session.add(OrderItem(order_id=o.id, product_id=prods[0].id, quantity=2, price=prods[0].price))
                session.commit()
    print("Seeded 4 demo accounts, sample products, and sample orders successfully!")


if __name__ == "__main__":
    seed()
