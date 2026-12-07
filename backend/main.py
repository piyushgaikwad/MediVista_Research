"""MediVista API: all feature routers registered in one authoritative app."""
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from backend.config import MAX_UPLOAD_BYTES
from backend.local_llm import available
from backend.simple_explanation_api import router as explanation_router
from backend.explainback_api import router as explainback_router
from backend.custom_model_api import router as model_router
from backend.nutrition_api import router as nutrition_router
from backend.prescription_api import router as prescription_router

app = FastAPI(title="MediVista | Complete Healthcare Research Prototype", version="2.0.0")
app.include_router(explanation_router)
app.include_router(explainback_router)
app.include_router(model_router)
app.include_router(nutrition_router)
app.include_router(prescription_router)

class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1500)
    report_context: str = Field(default="", max_length=14000)

class SummaryRequest(BaseModel):
    text: str = Field(min_length=1, max_length=14000)

@app.get("/")
def home():
    return {"message": "MediVista API", "docs": "/docs"}

@app.get("/health")
def health():
    from backend.rag_pipeline import index_status
    return {"status": "ok", "ollama_ready": available(), "knowledge": index_status()}

@app.post("/extract")
async def extract(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf", ".png", ".jpg", ".jpeg"}:
        raise HTTPException(400, "Only PDF, PNG, JPG and JPEG are supported")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File exceeds upload size limit")
    try:
        from backend.document_loader import extract_text
        text = extract_text(data, suffix)
        if not text.strip():
            raise ValueError("No text detected. Check scan quality and Tesseract installation.")
        return {"filename": Path(file.filename or "report").name, "text": text, "characters": len(text)}
    except Exception as exc:
        raise HTTPException(422, f"Could not extract report: {exc}") from exc

@app.post("/summarize")
def summarize(req: SummaryRequest):
    from backend.summarizer import summarize as make_summary
    try:
        return {"summary": make_summary(req.text)}
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc

@app.post("/index")
def index():
    from backend.rag_pipeline import index_documents
    try:
        return index_documents()
    except Exception as exc:
        raise HTTPException(503, f"Knowledge indexing failed: {exc}") from exc

@app.post("/chat")
def chat(req: ChatRequest):
    from backend.medical_chatbot import chat as answer
    try:
        return answer(req.question, req.report_context)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
