from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from verirag import audit
from verirag.extract import extract_pdf_bytes

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="VeriRAG interactive audit", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/audit")
async def api_audit(
    summary: str = Form(...),
    source_text: str = Form(""),
    query: str = Form(""),
    use_llm: str = Form("false"),
    pdf: UploadFile | None = File(None),
) -> dict:
    extracted = source_text
    if pdf is not None and pdf.filename:
        data = await pdf.read()
        if not data:
            raise HTTPException(400, "Empty PDF upload")
        extracted = (extracted + "\n" + extract_pdf_bytes(data)).strip()
    if not extracted.strip():
        raise HTTPException(400, "Provide source text or a PDF extract")
    result = audit(
        summary=summary,
        source_text=extracted,
        query=query,
        use_llm=use_llm.lower() in {"1", "true", "yes", "on"},
    )
    return result.model_dump()
