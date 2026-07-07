"""FastAPI surface for the autonomous document agent."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from .agent import Agent
from .config import OUTPUT_DIR, settings
from .schemas import AgentRequest, AgentResponse

app = FastAPI(
    title="Autonomous Document Agent",
    version="1.0.0",
    description="Plans and generates polished Word documents from a request.",
)
agent = Agent()


@app.get("/", response_class=HTMLResponse)
def root() -> HTMLResponse:
    frontend_path = Path(__file__).resolve().parent.parent / "frontend" / "index.html"
    return HTMLResponse(frontend_path.read_text(encoding="utf-8"))


@app.get("/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "llm_provider": settings.provider or "none",
        "llm_available": settings.llm_available,
        "planner": "llm" if settings.llm_available else "deterministic-fallback",
    }


@app.post("/agent", response_model=AgentResponse)
def run_agent(payload: AgentRequest) -> AgentResponse:
    response, _ = agent.handle(payload.request)
    return response


@app.get("/agent/{document_id}/document")
def download_document(document_id: str) -> FileResponse:
    # Guard against path traversal: only accept the generated hex ids.
    if not document_id.isalnum():
        raise HTTPException(status_code=400, detail="invalid document id")
    path: Path = OUTPUT_DIR / f"{document_id}.docx"
    if not path.exists():
        raise HTTPException(status_code=404, detail="document not found")
    return FileResponse(
        path,
        media_type=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
        filename=f"{document_id}.docx",
    )
