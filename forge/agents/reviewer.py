"""Agente revisor: avalia o artigo contra critérios objetivos.

A avaliação é um checklist determinístico (presença de seções, citação de
fontes, ausência de texto placeholder, tamanho mínimo). O score 0..1 alimenta
o ciclo de retry do orquestrador.
"""
from __future__ import annotations

from ..models import AgentResult, Kind, Task

THRESHOLD = 0.7


class ReviewerAgent:
    name = "reviewer"
    kind = Kind.REVIEW

    def handle(self, task: Task) -> AgentResult:
        article = str(task.payload.get("article", ""))
        checks = {
            "tem_introducao": "## Introdução" in article,
            "tem_conclusao": "## Conclusão" in article,
            "cita_fontes": article.count("(") >= 2 and "##" in article,
            "sem_placeholder": not any(
                token in article for token in ("TODO", "Lorem", "FIXME", "...")
            ),
            "tamanho_minimo": len(article) >= 200,
        }
        passed = sum(1 for ok in checks.values() if ok)
        score = passed / len(checks)
        failed = [name for name, ok in checks.items() if not ok]
        verdict = "approved" if score >= THRESHOLD else "rejected"
        feedback = [f"critério reprovado: {name}" for name in failed]
        return AgentResult(
            True,
            {
                "score": score,
                "verdict": verdict,
                "checks": checks,
                "feedback": feedback,
            },
        )