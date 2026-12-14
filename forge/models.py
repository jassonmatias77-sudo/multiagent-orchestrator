"""Modelos de dados: tarefas, mensagens e resultados dos agentes."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class Kind(str, Enum):
    """Tipos de tarefa que o orquestrador sabe despachar."""

    RESEARCH = "research"
    WRITE = "write"
    REVIEW = "review"


@dataclass
class Task:
    id: str
    kind: Kind
    payload: dict[str, Any] = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    attempts: int = 0
    result: "AgentResult | None" = None


@dataclass
class AgentResult:
    ok: bool
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass
class Message:
    sender: str
    recipient: str  # "*" = broadcast
    subject: str
    body: dict[str, Any] = field(default_factory=dict)