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

DEFAULT_IMAGES = [
    "/products/pens/pen-1.jpg",
    "/products/pens/pen-2.jpg",
    "/products/pens/pen-3.jpg",
    "/products/pens/pen-4.jpg",
    "/products/pens/pen-5.jpg",
]

CATEGORIES_DATA = {
    ("Pens", "pens"): [
        ("ปากกาหมึกซึม Emerald Gold 18K", "ปากกาหมึกซึมด้ามเรซินสีเขียวมรกต หัวทองคำ 18K เขียนลื่นระดับพรีเมียม", 1890.0, 25, ["Premium", "Popular"]),
        ("ปากกาเจลพรีเมียม KabShop 0.5mm", "ปากกาเจลหมึกดำแห้งไว ไม่ซึมกระดาษ เหมาะสำหรับจดเลคเชอร์", 45.0, 150, ["Value for Money", "Popular"]),
        ("ปากกาลูกลื่น Brass Executive", "ตัวด้ามทองเหลืองแท้ น้ำหนักสมดุล จับถนัดมือ", 450.0, 40, ["Premium"]),
        ("ปากกาหมึกซึม Minimalist Matte Black", "ดีไซน์เรียบหรูสีดำด้าน พร้อมหัวปากกาขนาด F", 790.0, 30, ["Creative", "Premium"]),
        ("ปากกาไฮไลท์ Pastel Set (6 สี)", "สีพาสเทลถนอมสายตา ไม่บังตัวอักษร", 129.0, 80, ["Education", "Cheap & Good"]),
        ("ปากกาตัดเส้น Fineliner 0.3mm", "หมึกกันน้ำ เหมาะสำหรับงานสเก็ตช์และเขียนแบบ", 65.0, 110, ["Creative"]),
        ("ปากกาพู่กัน Calligraphy Brush", "หัวพู่กันยืดหยุ่นสูง สำหรับเขียนอักษรวิจิตร", 159.0, 55, ["Creative"]),
        ("ปากกาลบได้ Erasable Gel 0.5mm", "เขียนผิดลบได้สะอาด ไม่ทิ้งรอยขูด", 39.0, 200, ["Education", "Cheap & Good"]),
        ("ปากกาลูกลื่น Multi-Pen 4-in-1", "รวม 3 สี + ดินสอกดในด้ามเดียว พกพาสะดวก", 220.0, 65, ["Value for Money"]),
        ("ปากกาเซ็นชื่อ Rollerball Gold Trim", "หมึกน้ำไหลสม่ำเสมอ เหมาะสำหรับเซ็นเอกสารสำคัญ", 590.0, 35, ["Premium"]),
    ],
    ("Notebooks", "notebooks"): [
        ("สมุดโน้ตปกแข็ง A5 Emerald Edition", "กระดาษถนอมสายตา 100 แกรม 160 หน้า เย็บกี่เปิดกางได้ 180 องศา", 240.0, 60, ["Premium", "Popular"]),
        ("สมุดโน้ต Pocket B6 พกพา", "ขนาดกะทัดรัด พกใส่กระเป๋าเสื้อได้ ปกกันน้ำ", 95.0, 120, ["Value for Money"]),
        ("สมุดกริด Dot Grid A4 สำหรับออกแบบ", "จุดไข่ปลา 5mm เหมาะสำหรับ Bullet Journal และงานดีไซน์", 185.0, 75, ["Creative"]),
        ("สมุดแพลนเนอร์รายสัปดาห์ Undated", "จัดตารางเวลาได้ตลอดทั้งปี ไม่จำกัดวันเริ่มต้น", 290.0, 45, ["Education", "Premium"]),
        ("สมุดสเก็ตช์ภาพ 160 แกรม", "กระดาษหนาพิเศษ รองรับสีไม้ สีน้ำ และหมึกซึม", 320.0, 40, ["Creative"]),
        ("สมุดจดเลคเชอร์ Cornell Note A4", "แบ่งช่องจดบันทึกและสรุปใจความสำคัญตามหลัก Cornell", 135.0, 90, ["Education"]),
        ("สมุดริมลวดสันห่วงปกใส", "เปิดพับง่าย กระดาษเรียบเนียน 80 แกรม", 79.0, 140, ["Cheap & Good"]),
        ("สมุดบันทึกปกหนัง PU สีดำทอง", "มาพร้อมสายรัดยางยืดและที่คั่นหนังสือริบบิ้น", 350.0, 30, ["Premium"]),
        ("สมุดโน้ตกระดาษรีไซเคิล Eco Kraft", "เป็นมิตรต่อสิ่งแวดล้อม เนื้อกระดาษสีน้ำตาลธรรมชาติ", 69.0, 100, ["Cheap & Good"]),
        ("สมุดคำศัพท์ Vocabulary Book", "ขนาดพกพา แบ่งคอลัมน์คำศัพท์และความหมายชัดเจน", 55.0, 160, ["Education", "Cheap & Good"]),
    ],
    ("Erasers & Tools", "erasers-tools"): [
        ("ยางลบไร้ฝุ่น Dust-Free Pro", "ลบสะอาดหมดจด เศษยางลบจับตัวเป็นก้อน", 20.0, 300, ["Cheap & Good", "Popular"]),
        ("เทปลบคำผิด Correction Tape 5mm", "เนื้อเทปเนียนเรียบ เขียนทับได้ทันทีไม่สะดุด", 35.0, 180, ["Value for Money"]),
        ("ไม้บรรทัดเหล็ก Stainless 30cm", "สเกลเลเซอร์คมชัด ไม่ลอก ไม่เป็นสนิม", 65.0, 95, ["Education"]),
        ("ชุดวงเวียนเรขาคณิต Precision Set", "บรรจุในกล่องเหล็กแข็งแรง พร้อมไส้ดินสอสำรอง", 189.0, 40, ["Education"]),
        ("คัตเตอร์สแตนเลส Auto-Lock", "ใบมีดทำมุม 30 องศา คมกริบ สำหรับงานตัดละเอียด", 85.0, 70, ["Creative"]),
        ("แผ่นรองตัด Cutting Mat A3", "เนื้อ PVC หนา 3mm รอยกรีดสมานตัวได้เอง", 290.0, 35, ["Creative"]),
        ("คลิปหนีบกระดาษ Gold Binder Clips", "สีทองหรูหรา แพ็ก 12 ชิ้น แข็งแรงไม่เป็นสนิม", 59.0, 120, ["Premium"]),
        ("กบเหลาดินสอ 2 รู พร้อมกล่องเก็บ", "ใบมีดเหล็กกล้า เหลาเรียบไม่กินเนื้อไม้", 45.0, 110, ["Cheap & Good"]),
        ("กระดาษโน้ตกาวในตัว Sticky Notes Set", "สีเอิร์ธโทน กาวติดแน่น ลอกออกไม่ทิ้งคราบ", 75.0, 130, ["Value for Money"]),
        ("ที่จัดระเบียบโต๊ะเครื่องเขียน Acrylic", "ช่องแบ่งอเนกประสงค์ 5 ช่อง ใสสะอาดตา", 250.0, 25, ["Premium"]),
    ],
    ("Books", "books"): [
        ("สรุปสูตรคณิตศาสตร์ ม.ปลาย ฉบับสมบูรณ์", "รวบรวมสูตรและตัวอย่างโจทย์พร้อมเฉลยละเอียด", 295.0, 50, ["Education", "Popular"]),
        ("คู่มือฝึกเขียนอักษรวิจิตร Calligraphy", "ปูพื้นฐานตั้งแต่การจับปากกาจนถึงการออกแบบตัวอักษร", 380.0, 30, ["Creative"]),
        ("วิทยาศาสตร์รอบตัว: ฟิสิกส์และเคมีประยุกต์", "อธิบายหลักการทางวิทยาศาสตร์ด้วยภาพประกอบเข้าใจง่าย", 320.0, 40, ["Education"]),
        ("ประวัติศาสตร์โลกฉบับย่อ Illustrated", "ไทม์ไลน์เหตุการณ์สำคัญของโลกตั้งแต่อดีตถึงปัจจุบัน", 450.0, 25, ["Education", "Premium"]),
        ("เทคนิคการจดโน้ต Visual Note-Taking", "เปลี่ยนการจดบันทึกธรรมดาให้เป็นภาพจำที่ทรงพลัง", 265.0, 55, ["Creative", "Value for Money"]),
        ("สังคมศึกษาและเศรษฐศาสตร์เบื้องต้น", "ปูพื้นฐานความเข้าใจระบบเศรษฐกิจและการเงินส่วนบุคคล", 240.0, 45, ["Education"]),
        ("ศิลปะการจัดองค์ประกอบสี Color Theory", "คู่มือจับคู่สีสำหรับนักออกแบบและผู้เริ่มต้น", 390.0, 28, ["Creative", "Premium"]),
        ("รวมข้อสอบ GAT/PAT ย้อนหลัง พร้อมเฉลย", "ฝึกทำข้อสอบจริงพร้อมเทคนิคการตัดช้อยส์", 280.0, 60, ["Education"]),
        ("Mindset แห่งความสำเร็จและการจัดการเวลา", "เทคนิคบริหารเวลาสำหรับนักเรียนและคนทำงาน", 220.0, 70, ["Value for Money"]),
        ("คู่มือการวาดภาพ Sketching Urban & Nature", "สอนวาดทิวทัศน์และสถาปัตยกรรมด้วยปากกาตัดเส้น", 350.0, 35, ["Creative"]),
    ],
}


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

        # Clear old categories/products to reseed cleanly with 4x10
        for oi in session.exec(select(OrderItem)).all():
            session.delete(oi)
        for o in session.exec(select(Order)).all():
            session.delete(o)
        for p in session.exec(select(Product)).all():
            session.delete(p)
        for c in session.exec(select(Category)).all():
            session.delete(c)
        session.commit()

        all_products = []
        for (cat_name, cat_slug), items in CATEGORIES_DATA.items():
            cat = Category(name=cat_name, slug=cat_slug)
            session.add(cat)
            session.commit()
            session.refresh(cat)

            for name, desc, price, stock, tags in items:
                prod = Product(
                    category_id=cat.id,
                    name=name,
                    description=desc,
                    price=price,
                    stock=stock,
                    image_urls=list(DEFAULT_IMAGES),
                    tags=tags,
                )
                session.add(prod)
                all_products.append(prod)
        session.commit()

        user = session.exec(select(Profile).where(Profile.email == "user@kabshop.com")).first()
        if user and all_products:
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
                session.add(
                    OrderItem(
                        order_id=o.id,
                        product_id=all_products[0].id,
                        quantity=2,
                        price=all_products[0].price,
                    )
                )
            session.commit()

    print(f"Seeded 4 categories, {len(all_products)} products (5 images each), and 15 historical orders!")


if __name__ == "__main__":
    seed()
