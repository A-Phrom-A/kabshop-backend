import os
from typing import List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session

from app.database import get_session
from app.models import Profile
from app.auth import require_admin
from app.rag import reindex_products, search_products_rag

router = APIRouter(prefix="/api", tags=["AI Chat & RAG"])


class ChatMessageIn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessageIn]
    roomType: Optional[str] = "ai_recommender"


@router.post("/rag/reindex")
def trigger_reindex(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_admin),
):
    count = reindex_products(session)
    return {"status": "ok", "indexed_products": count}


@router.post("/chat")
def chat_endpoint(req: ChatRequest, session: Session = Depends(get_session)):
    user_query = req.messages[-1].content if req.messages else ""
    matches = search_products_rag(user_query, session, top_k=5)

    product_ids = [p.id for p, _ in matches]
    context_lines = [
        f"- {p.name} ({p.price} บาท): {p.description or ''}" for p, _ in matches
    ]
    context_text = "\n".join(context_lines) if context_lines else "ไม่พบสินค้าที่ตรงกันในระบบ"

    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key and matches:
        import google.generativeai as genai

        genai.configure(api_key=gemini_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        prompt = (
            "คุณคือผู้ช่วยแนะนำสินค้าของร้าน KabShop ตอบเป็นภาษาไทยอย่างสุภาพและกระชับ\n"
            f"คำถามลูกค้า: {user_query}\n"
            f"สินค้าที่ค้นพบจากระบบ RAG:\n{context_text}\n"
            "แนะนำสินค้าที่เหมาะสมจากรายการด้านบนให้ลูกค้า"
        )
        response = model.generate_content(prompt)
        reply = response.text
    elif matches:
        reply = "สินค้าที่แนะนำสำหรับคุณ:\n" + context_text
    else:
        reply = "ขออภัยครับ ยังไม่พบสินค้าที่ตรงกับคำค้นหาในระบบ"

    return {
        "reply": reply,
        "productIds": product_ids,
    }
