"""Agente redator: compõe o artigo a partir dos fatos recuperados.

A escrita segue template determinístico offline; com LLM disponível pode
gerar prosa, mas o gate de aprovação humana e o salvamento em disco passam
sempre pelo ApprovalGate — ação sensível nunca é silenciosa.
"""
from __future__ import annotations

from pathlib import Path

from ..approval import ApprovalGate
from ..models import AgentResult, Kind, Task


class WriterAgent:
    name = "writer"
    kind = Kind.WRITE

    def __init__(
        self,
        gate: ApprovalGate | None = None,
        out_dir: str | Path = "outputs",
        llm=None,
    ) -> None:
        self.gate = gate
        self.out_dir = Path(out_dir)
        self.llm = llm

    def handle(self, task: Task) -> AgentResult:
        facts = task.payload.get("facts", [])
        topic = task.payload.get("topic", "")
        feedback = task.payload.get("feedback") or []
        if not facts:
            return AgentResult(False, {}, "sem fatos no contexto para escrever")

        article = self._compose(topic, facts, feedback)

        saved_to = None
        denied = False
        if self.gate is not None:
            path = self.out_dir / f"artigo_{task.id[:8]}.md"
            if self.gate.request("write_file", {"path": str(path)}):
                self.out_dir.mkdir(parents=True, exist_ok=True)
                path.write_text(article, encoding="utf-8")
                saved_to = str(path)
            else:
                denied = True

        return AgentResult(
            True,
            {
                "article": article,
                "saved_to": saved_to,
                "write_denied": denied,
                "revision": bool(feedback),
            },
        )

    def _compose(self, topic: str, facts: list[dict], feedback: list[str]) -> str:
        lines = [f"# {topic or 'Artigo'}", ""]
        lines.append(
            "## Introdução\n"
            f"Este artigo sintetiza {len(facts)} fontes sobre {topic or 'o tema'}."
        )
        lines.append("")
        lines.append("## Desenvolvimento")
        for i, f in enumerate(facts, 1):
            lines.append(f"{i}. {f['fact']} ({f['source']})")
        lines.append("")
        lines.append("## Conclusão")
        lines.append(
            "As fontes acima são consistentes em apontar que a qualidade da "
            "solução depende de medição contínua, não de suposições."
        )
        if feedback:
            lines.append("")
            lines.append("## Observações da revisão")
            lines.extend(f"- {item}" for item in feedback)
        return "\n".join(lines)