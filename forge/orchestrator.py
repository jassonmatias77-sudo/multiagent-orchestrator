"""Orquestrador central: planeja, despacha, controla e avalia.

Ciclo: pesquisa → escrita → revisão. Se o revisor reprova (score abaixo do
limiar), o orquestrador reinjecta o feedback na escrita e reexecuta, até
`max_retries`. Cada evento (início, fim, retry, aprovação) vai para um log
JSONL estruturado — a execução é observável e auditável.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .agents.researcher import ResearcherAgent
from .agents.reviewer import ReviewerAgent
from .agents.writer import WriterAgent
from .approval import ApprovalGate
from .bus import MessageBus
from .models import AgentResult, Kind, Message, Task, TaskStatus

REVIEW_THRESHOLD = 0.7


@dataclass
class ExecutionReport:
    topic: str
    tasks_total: int = 0
    tasks_done: int = 0
    retries: int = 0
    review_score: float | None = None
    verdict: str | None = None
    approved_actions: int = 0
    denied_actions: int = 0
    wall_time_ms: int = 0
    article_chars: int = 0
    saved_to: str | None = None
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class Orchestrator:
    def __init__(
        self,
        bus: MessageBus | None = None,
        gate: ApprovalGate | None = None,
        log_path: str | Path | None = None,
        max_retries: int = 2,
    ) -> None:
        self.bus = bus or MessageBus()
        self.gate = gate or ApprovalGate(mode="auto")
        self.max_retries = max_retries
        self.log_path = Path(log_path) if log_path else None
        self.agents = {
            Kind.RESEARCH: ResearcherAgent(),
            Kind.WRITE: WriterAgent(gate=self.gate),
            Kind.REVIEW: ReviewerAgent(),
        }

    # ------------------------------------------------------------------ API

    def plan(self, topic: str) -> list[Task]:
        research = Task(id=self._uid(), kind=Kind.RESEARCH, payload={"topic": topic})
        write = Task(
            id=self._uid(),
            kind=Kind.WRITE,
            payload={"topic": topic},
            depends_on=[research.id],
        )
        review = Task(
            id=self._uid(),
            kind=Kind.REVIEW,
            payload={},
            depends_on=[write.id],
        )
        return [research, write, review]

    def run(self, topic: str) -> ExecutionReport:
        started = time.perf_counter()
        report = ExecutionReport(topic=topic)
        tasks = self.plan(topic)
        by_id: dict[str, Task] = {t.id: t for t in tasks}
        pending = list(tasks)
        report.tasks_total = len(tasks)

        while pending:
            ready = [
                t
                for t in pending
                if all(by_id[d].status == TaskStatus.DONE for d in t.depends_on)
            ]
            if not ready:
                report.errors.append("deadlock: dependências não resolvidas")
                break
            task = ready[0]
            pending.remove(task)
            self._execute(task, by_id, report)
            self._maybe_retry(task, by_id, pending, report)

        report.tasks_done = sum(
            1 for t in by_id.values() if t.status == TaskStatus.DONE
        )
        report.wall_time_ms = int((time.perf_counter() - started) * 1000)
        report.approved_actions = self.gate.approved
        report.denied_actions = self.gate.denied
        self._log(
            {
                "event": "run_end",
                "topic": topic,
                "tasks_done": report.tasks_done,
                "retries": report.retries,
                "wall_time_ms": report.wall_time_ms,
                "errors": report.errors,
            }
        )
        return report

    # ------------------------------------------------------------- internals

    def _execute(self, task: Task, by_id: dict[str, Task], report: ExecutionReport) -> None:
        agent = self.agents[task.kind]
        task.status = TaskStatus.RUNNING
        task.attempts += 1
        self._log({"event": "task_start", "id": task.id, "kind": task.kind.value, "attempt": task.attempts})

        # Encadeamento de contexto: tarefa de escrita recebe fatos da pesquisa.
        if task.kind == Kind.WRITE:
            research = next(
                (by_id[d] for d in task.depends_on if by_id[d].kind == Kind.RESEARCH),
                None,
            )
            if research and research.result and research.result.ok:
                task.payload.update(research.result.data)
        if task.kind == Kind.REVIEW:
            write = next(
                (by_id[d] for d in task.depends_on if by_id[d].kind == Kind.WRITE),
                None,
            )
            if write and write.result and write.result.ok:
                task.payload["article"] = write.result.data.get("article", "")

        try:
            result: AgentResult = agent.handle(task)
        except Exception as exc:  # controle de execução: falha não derruba o todo
            result = AgentResult(False, {}, f"{type(exc).__name__}: {exc}")

        task.result = result
        task.status = TaskStatus.DONE if result.ok else TaskStatus.FAILED
        self._log(
            {
                "event": "task_end",
                "id": task.id,
                "kind": task.kind.value,
                "ok": result.ok,
                "error": result.error,
            }
        )
        self.bus.publish(
            Message(
                sender=agent.name,
                recipient="orchestrator",
                subject=f"{task.kind.value}:{task.id[:8]}",
                body={"ok": result.ok, "error": result.error},
            )
        )

        if not result.ok:
            report.errors.append(f"{task.kind.value} falhou: {result.error}")
            return

        if task.kind == Kind.REVIEW:
            report.review_score = result.data.get("score")
            report.verdict = result.data.get("verdict")
        if task.kind == Kind.WRITE:
            article = result.data.get("article", "")
            report.article_chars = len(article)
            report.saved_to = result.data.get("saved_to")

    def _maybe_retry(
        self,
        review: Task,
        by_id: dict[str, Task],
        pending: list[Task],
        report: ExecutionReport,
    ) -> None:
        if review.kind != Kind.REVIEW or review.status != TaskStatus.DONE:
            return
        if not review.result or not review.result.ok:
            return
        score = review.result.data.get("score", 0.0)
        if score >= REVIEW_THRESHOLD:
            return
        if report.retries >= self.max_retries:
            report.errors.append(
                f"reprovação persistente do revisor (score={score:.2f}) após "
                f"{report.retries} retries"
            )
            return
        report.retries += 1
        write = next(
            (by_id[d] for d in review.depends_on if by_id[d].kind == Kind.WRITE),
            None,
        )
        if write is None:
            return
        # Reescreve com feedback; nova revisão depende da nova escrita.
        write.payload["feedback"] = review.result.data.get("feedback", [])
        write.payload.pop("facts", None)  # força novo encadeamento da pesquisa
        new_write = Task(
            id=self._uid(),
            kind=Kind.WRITE,
            payload=dict(write.payload),
            depends_on=[d for d in write.depends_on],
        )
        new_review = Task(
            id=self._uid(),
            kind=Kind.REVIEW,
            payload={},
            depends_on=[new_write.id],
        )
        by_id[new_write.id] = new_write
        by_id[new_review.id] = new_review
        report.tasks_total += 2
        pending.extend([new_write, new_review])
        self._log(
            {
                "event": "retry",
                "score": score,
                "new_write": new_write.id,
                "feedback": review.result.data.get("feedback", []),
            }
        )

    def _uid(self) -> str:
        return uuid.uuid4().hex[:12]

    def _log(self, entry: dict) -> None:
        if not self.log_path:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        entry["ts"] = time.time()
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")