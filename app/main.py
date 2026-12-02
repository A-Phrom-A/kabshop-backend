from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

app = FastAPI(title="KabShop Backend & RAG API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    roomType: Optional[str] = "ai_recommender"


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "kabshop-backend"}


@app.post("/api/chat")
def chat_endpoint(req: ChatRequest):
    # TODO: Integrate FAISS/SentenceTransformer RAG + Gemini/HF LLM
    last_msg = req.messages[-1].content if req.messages else ""
    return {
        "reply": f"Backend RAG พร้อมใช้งานแล้ว (ได้รับข้อความ: {last_msg})",
        "productIds": [],
    }
