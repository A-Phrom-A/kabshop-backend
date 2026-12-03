import os
import re
from typing import List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session

from app.database import get_session
from app.models import Profile
from app.auth import require_admin
from app.rag import reindex_products, search_products_rag

router = APIRouter(prefix="/api", tags=["AI Chat & RAG"])

STORE_KNOWLEDGE = """
ข้อมูลร้าน KabShop (ร้านเครื่องเขียนและหนังสือพรีเมียม):
- หมวดหมู่สินค้า: ปากกา (Pens), ดินสอ (Pencils), ยางลบ (Erasers), เทปลบคำผิด (Correction), อุปกรณ์เครื่องเขียน (Various Tools), สมุดโน้ต (Notebooks), สมุดพกพา (Pocket Notebooks), หนังสือคณิตศาสตร์, วิทยาศาสตร์, สังคม, ประวัติศาสตร์
- การชำระเงิน: รองรับการสแกน QR Code PromptPay (ต้อง Login เป็น User ก่อนจึงจะสั่งซื้อและชำระเงินได้ ส่วน Guest สามารถดูสินค้าและคุยกับ AI ได้)
- การจัดส่ง: จัดส่งทุกวันจันทร์-เสาร์ ตัดรอบ 14:00 น. ฟรีค่าส่งเมื่อยอดสั่งซื้อครบ 500 บาท
- เวลาบริการแอดมิน: 09:00 - 20:00 น. ทุกวัน
- จุดเด่น: มีแบบสอบถาม Bespoke Journey สไตล์ MBTI ช่วยเลือกเครื่องเขียนที่ตรงบุคลิก
"""

GREETING_PATTERNS = re.compile(
    r"^(hi|hello|hey|สวัสดี|หวัดดี|ดีครับ|ดีค่ะ|ทัก|ทักทาย|yo|good morning|good afternoon|good evening|ขอบคุณ|thank you|thanks|ok|โอเค|บาย|bye)[\s!?.ครับค่ะ]*$",
    re.IGNORECASE,
)

STORE_FAQ_KEYWORDS = [
    "ส่ง", "จัดส่ง", "ค่าส่ง", "จ่าย", "ชำระ", "โอน", "promptpay", "เปิด", "ปิด", "กี่โมง",
    "ติดต่อ", "แอดมิน", "ร้าน", "login", "สมัคร", "guest", "order", "ออเดอร์", "ติดตาม", "tracking",
]


class ChatMessageIn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessageIn]
    roomType: Optional[str] = "ai_recommender"


def _is_greeting_or_thanks(text: str) -> bool:
    return bool(GREETING_PATTERNS.match(text.strip()))


def _is_store_faq_only(text: str) -> bool:
    low = text.lower()
    has_faq = any(k in low for k in STORE_FAQ_KEYWORDS)
    product_words = ["ปากกา", "ดินสอ", "สมุด", "หนังสือ", "ยางลบ", "คัตเตอร์", "ไม้บรรทัด", "เทป", "แนะนำ", "หา", "ซื้อ", "ราคา", "pen", "pencil", "book", "notebook", "eraser"]
    has_prod = any(w in low for w in product_words)
    return has_faq and not has_prod


def _build_contextual_query(messages: List[ChatMessageIn]) -> str:
    user_msgs = [m.content.strip() for m in messages if m.role == "user" and not _is_greeting_or_thanks(m.content)]
    if not user_msgs:
        return ""
    # Combine up to last 3 meaningful user turns so follow-up questions keep context
    return " | ".join(user_msgs[-3:])


def _human_fallback_reply(user_query: str, matches, is_greeting: bool, is_faq: bool) -> tuple[str, list[str]]:
    if is_greeting:
        low = user_query.lower()
        if "ขอบคุณ" in low or "thank" in low:
            return "ยินดีมากเลยครับ! หากอยากให้ช่วยแนะนำปากกา สมุด หรือหนังสือเล่มไหนเพิ่มเติม ทักถามได้ตลอดเลยนะครับ 😊", []
        return (
            "สวัสดีครับ! ยินดีต้อนรับสู่ KabShop ✨ ผมเป็นผู้ช่วยแนะนำเครื่องเขียนและหนังสือครับ\n"
            "บอกได้เลยนะครับว่ากำลังมองหาอะไร เช่น \"ปากกาเขียนลื่นๆ ไว้จดเลคเชอร์\" หรือ \"สมุดโน้ตมินิมอล\" เดี๋ยวผมช่วยคัดมาให้ครับ!",
            [],
        )

    if is_faq:
        low = user_query.lower()
        if any(w in low for w in ["ส่ง", "ค่าส่ง", "จัดส่ง"]):
            return "ร้านจัดส่งทุกวันจันทร์–เสาร์ (ตัดรอบ 14:00 น.) ครับ และส่งฟรีเมื่อสั่งซื้อครบ 500 บาทขึ้นไปครับ 📦", []
        if any(w in low for w in ["จ่าย", "ชำระ", "โอน", "promptpay"]):
            return "สามารถชำระเงินผ่าน QR Code PromptPay ในหน้าตะกร้าสินค้าได้เลยครับ (กรุณาเข้าสู่ระบบก่อนทำรายการสั่งซื้อนะครับ) 💳", []
        if any(w in low for w in ["เปิด", "ปิด", "กี่โมง", "ติดต่อ", "แอดมิน"]):
            return "แอดมินพร้อมดูแลเวลา 09:00–20:00 น. ทุกวันครับ หรือกดสลับไปห้อง Talk to Admin เพื่อฝากข้อความไว้ได้เลยครับ 💬", []
        return "KabShop เป็นร้านเครื่องเขียนและหนังสือพรีเมียม มีครบ 11 หมวดหมู่เลยครับ อยากสอบถามข้อมูลส่วนไหนหรือให้แนะนำสินค้าชิ้นไหนแจ้งได้เลยครับ!", []

    if not matches:
        return "ขออภัยครับ ยังหาสินค้าที่ตรงกับคำอธิบายนี้ไม่เจอ ลองบอกหมวดหมู่หรือลักษณะการใช้งานเพิ่มเติมอีกนิดได้ไหมครับ เช่น ปากกา สมุด หรือหนังสือ?", []

    top_lines = [f"• **{p.name}** ({p.price:,.0f} บาท) — {p.description or ''}" for p, _ in matches]
    reply = (
        f"จากที่คุณมองหาเรื่อง \"{user_query}\" ผมคัดสินค้าที่เหมาะที่สุดมาฝากครับ:\n\n"
        + "\n".join(top_lines)
        + "\n\nสามารถกดดูรายละเอียดหรือเพิ่มลงตะกร้าจากการ์ดด้านล่างได้เลยนะครับ หากอยากปรับงบหรือเปลี่ยนสไตล์บอกผมต่อได้เลย!"
    )
    return reply, [p.id for p, _ in matches]


@router.post("/rag/reindex")
def trigger_reindex(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    count = reindex_products(session)
    return {"status": "ok", "indexed_products": count}


@router.post("/chat")
def chat_endpoint(req: ChatRequest, session: Session = Depends(get_session)):
    user_query = req.messages[-1].content.strip() if req.messages else ""
    if not user_query:
        return {"reply": "สวัสดีครับ มีอะไรให้ KabShop ช่วยดูแลไหมครับ?", "productIds": []}

    is_greeting = _is_greeting_or_thanks(user_query)
    is_faq = _is_store_faq_only(user_query)

    # Only run FAISS product retrieval when the user isn't just saying hi/thanks
    matches = []
    if not is_greeting and not is_faq:
        ctx_query = _build_contextual_query(req.messages) or user_query
        matches = search_products_rag(ctx_query, session, top_k=4)

    product_ids = [p.id for p, _ in matches]
    context_lines = [
        f"- [ID: {p.id}] {p.name} (ราคา {p.price:,.0f} บาท, สต็อก {p.stock}): {p.description or ''}"
        for p, _ in matches
    ]
    context_text = "\n".join(context_lines) if context_lines else "ไม่มีสินค้าที่ค้นพบในรอบนี้"

    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
    if gemini_key:
        try:
            import google.generativeai as genai

            genai.configure(api_key=gemini_key)
            history_text = "\n".join(
                f"{'ลูกค้า' if m.role == 'user' else 'ผู้ช่วย KabShop'}: {m.content}"
                for m in req.messages[-8:]
            )
            system_instruction = (
                "คุณคือพนักงานแนะนำสินค้าและดูแลลูกค้าของร้าน KabShop ที่เป็นมิตร มีไหวพริบ และคุยเป็นธรรมชาติเหมือนมนุษย์ "
                "ตอบภาษาเดียวกับลูกค้า (ไทยหรืออังกฤษ) ให้กระชับ อบอุ่น และจำบริบทการคุยก่อนหน้าได้\n\n"
                f"{STORE_KNOWLEDGE}\n"
                "กติกาการตอบ:\n"
                "1. ถ้าลูกค้าแค่ทักทาย (เช่น HI, สวัสดี) หรือถามข้อมูลร้าน ให้ตอบคุยอย่างเป็นธรรมชาติโดยไม่ต้องยัดเยียดรายการสินค้า\n"
                "2. ถ้าลูกค้าถามหาสินค้าหรือขอคำแนะนำ ให้อ้างอิงเฉพาะสินค้าจากรายการ RAG ด้านล่าง (ห้ามแต่งชื่อสินค้าเอง)\n"
                "3. ถ้าไม่แน่ใจหรือลูกค้าอยากได้แนวไหนเพิ่มเติม ให้ถามกลับสั้นๆ อย่างสุภาพเหมือนพนักงานขายมืออาชีพ"
            )
            prompt = (
                f"{system_instruction}\n\n"
                f"=== ประวัติการสนทนาล่าสุด ===\n{history_text}\n\n"
                f"=== สินค้าที่ค้นพบจากระบบ RAG ===\n{context_text}\n\n"
                "คำตอบของคุณ:"
            )
            model = genai.GenerativeModel("gemini-2.0-flash")
            response = model.generate_content(prompt)
            reply = (response.text or "").strip()
            if reply:
                return {"reply": reply, "productIds": product_ids}
        except Exception:
            pass

    reply, fallback_ids = _human_fallback_reply(user_query, matches, is_greeting, is_faq)
    return {"reply": reply, "productIds": fallback_ids}
