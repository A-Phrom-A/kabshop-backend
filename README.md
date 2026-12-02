# KabShop Backend & RAG API

FastAPI backend with Vector Search RAG for KabShop, ready to deploy on **Hugging Face Spaces (Docker)**.

## Local Development
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 7860
```

## Endpoints
- `GET /health` - Health check
- `POST /api/chat` - AI Product Recommender (RAG)
