"""FastAPI backend for local development and the Render web service.

Run locally:   uvicorn app:app --reload        then open http://127.0.0.1:8000
Production frontend: React on Vercel; the repository-root api.py exports this app.
"""
import os
from pathlib import Path

from fastapi import FastAPI, Response, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from agent.graph import run_question, run_workflow
from agent.schemas import WorkflowRequest, WorkflowResponse
from agent.evidence import EvidenceUnavailable, get_evidence_store
from agent.chat import ChatRequest, ChatResponse, run_chat

app = FastAPI(title="Project Sankalp pilot")
ROOT = Path(__file__).resolve().parent


def configure_cors(application: FastAPI):
    """Allow only configured frontend origins; provider keys stay on the backend."""
    origins = [value.strip().rstrip('/') for value in os.getenv(
        'ALLOWED_ORIGINS', 'http://127.0.0.1:5173,http://localhost:5173').split(',') if value.strip()]
    application.add_middleware(CORSMiddleware, allow_origins=origins,
        allow_credentials=False, allow_methods=['GET','POST'], allow_headers=['Content-Type'])


configure_cors(app)


class Ask(BaseModel):
    question: str


@app.get("/api/health")
def health():
    """Quick check that the deployment is alive and the key is configured."""
    return {"ok": True, "model_key_set": bool(os.getenv("OPENROUTER_API_KEY")), "extraction_key_set": bool(os.getenv("OPENROUTER_API_KEY"))}


@app.post("/api/ask")
def ask(body: Ask):
    """Run one question through the graph and return the answer and the evidence."""
    try:
        return run_question(body.question)
    except ValueError as err:  # missing key or bad input: say so instead of a bare 500
        return JSONResponse({"error": str(err)}, status_code=503)


@app.get("/")
def index():
    return FileResponse(ROOT / "public" / "index.html")


@app.post("/api/workflows/review", response_model=WorkflowResponse)
def review(body: WorkflowRequest, response: Response):
    """Screen an existing claim or one structured claim line without issuing credit."""
    try:
        result = run_workflow(body)
    except EvidenceUnavailable as err:
        return JSONResponse({"error": str(err)}, status_code=503)
    response.status_code = {"not_implemented": 501, "record_not_found": 404, "batch_not_found": 404, "stock_snapshot_not_found":404, "extraction_unavailable": 503, "extraction_invalid": 502}.get(result.status, 200)
    return result


@app.get("/api/schemes/catalog")
def scheme_catalog():
    """Versioned registered terms and validated master choices for a proposed order."""
    try:
        return get_evidence_store().scheme_catalog()
    except EvidenceUnavailable as err:
        return JSONResponse({"error":str(err)},status_code=503)


@app.get("/api/overview")
def overview():
    """Dashboard aggregates the same workflow tools; no static discovery fallback."""
    from agent.claim_tools import get_overview
    try:
        return get_overview.invoke({})
    except EvidenceUnavailable as err:
        return JSONResponse({"error":str(err)},status_code=503)


@app.get("/api/savings")
def savings():
    from agent.claim_tools import get_savings_opportunities
    try:
        return get_savings_opportunities.invoke({})
    except EvidenceUnavailable as err:
        return JSONResponse({"error":str(err)},status_code=503)


@app.get('/api/stock/fefo')
def fefo_review(cnf_code: str = '', sku_code: str = '', batch_no: str = '',
                month: str = Query('', pattern=r'^(|\d{4}-(0[1-9]|1[0-2]))$'),
                page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)):
    try:
        return get_evidence_store().fefo_review(cnf_code,sku_code,batch_no,month,page,page_size)
    except EvidenceUnavailable as err:
        return JSONResponse({'error':str(err)},status_code=503)


@app.post("/api/chat",response_model=ChatResponse)
def chat(body:ChatRequest,response:Response):
    result=run_chat(body)
    response.status_code=503 if result.state=="unavailable" else 200
    return result


# On Vercel the public/ folder is served by the platform, and Vercel's docs say not to
# mount it. On your laptop nothing serves it, so mount it only when not on Vercel.
if not os.getenv("VERCEL"):
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=ROOT / "public"), name="public")
