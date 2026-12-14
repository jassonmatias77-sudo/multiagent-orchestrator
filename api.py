"""API FastAPI opcional sobre o orquestrador.

O núcleo não depende de FastAPI; instale os extras para usar este módulo:
    pip install -r requirements-api.txt
    uvicorn api:app --port 8000
"""
from __future__ import annotations

try:
    from fastapi import FastAPI
    from pydantic import BaseModel, Field
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "FastAPI não instalado. Use: pip install -r requirements-api.txt"
    ) from exc

from forge import ApprovalGate, MessageBus, Orchestrator

app = FastAPI(title="multiagent-orchestrator", version="1.0.0")


class RunRequest(BaseModel):
    topic: str = Field(..., min_length=2, examples=["rag"])
    gate: str = Field("auto", examples=["auto", "deny", "interactive"])
    max_retries: int = Field(2, ge=0, le=5)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/run")
def run(req: RunRequest) -> dict:
    gate = ApprovalGate(mode=req.gate)
    orch = Orchestrator(bus=MessageBus(), gate=gate, max_retries=req.max_retries)
    report = orch.run(req.topic)
    return report.to_dict()