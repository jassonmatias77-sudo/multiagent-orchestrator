"""CLI do orquestrador multiagente.

Uso:
    python main.py --demo                     # roda a demonstração offline
    python main.py --topic "agentes"          # tópico do corpus offline
    python main.py --topic rag --llm          # usa Ollama se disponível
    python main.py --gate interactive         # aprovação manual por terminal
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from forge import ApprovalGate, MessageBus, Orchestrator
from forge.llm import OllamaClient


def build_orchestrator(args) -> Orchestrator:
    log_path = Path(args.data_dir) / "run.jsonl"
    gate = ApprovalGate(mode=args.gate, log_path=Path(args.data_dir) / "approvals.jsonl")
    bus = MessageBus()
    orch = Orchestrator(bus=bus, gate=gate, log_path=log_path, max_retries=args.max_retries)
    if args.llm:
        client = OllamaClient(url=args.ollama_url, model=args.ollama_model)
        if client.available():
            from forge import Kind

            orch.agents[Kind.WRITE].llm = client
            print(f"[llm] Ollama acessível em {args.ollama_url} ({args.ollama_model})")
        else:
            print("[llm] Ollama inacessível — modo determinístico offline")
    return orch


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Orquestrador multiagente")
    parser.add_argument("--topic", default="rag", help="tópico da pesquisa (corpus offline: rag, agentes, ml)")
    parser.add_argument("--demo", action="store_true", help="roda a demonstração e grava data/evidencia.json")
    parser.add_argument("--llm", action="store_true", help="tenta usar Ollama local")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--ollama-model", default="llama3.2")
    parser.add_argument("--gate", choices=("auto", "deny", "interactive"), default="auto")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--data-dir", default="data")
    args = parser.parse_args(argv)

    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    orch = build_orchestrator(args)
    report = orch.run(args.topic)

    print(f"tópico:            {report.topic}")
    print(f"tarefas concluídas: {report.tasks_done}/{report.tasks_total}")
    print(f"retries:           {report.retries}")
    print(f"score do revisor:  {report.review_score}")
    print(f"veredito:          {report.verdict}")
    print(f"aprovações:        {report.approved_actions} ok / {report.denied_actions} negadas")
    artigo_msg = f"artigo:            {report.article_chars} chars"
    if report.saved_to:
        artigo_msg += f" -> {report.saved_to}"
    print(artigo_msg)
    print(f"tempo:             {report.wall_time_ms} ms")
    for err in report.errors:
        print(f"ERRO: {err}", file=sys.stderr)

    if args.demo:
        evidencia = {
            "topico": report.topic,
            "tarefas_total": report.tasks_total,
            "tarefas_concluidas": report.tasks_done,
            "retries": report.retries,
            "review_score": report.review_score,
            "verdict": report.verdict,
            "aprovacoes": report.approved_actions,
            "negacoes": report.denied_actions,
            "artigo_chars": report.article_chars,
            "salvo_em": report.saved_to,
            "wall_time_ms": report.wall_time_ms,
            "erros": report.errors,
        }
        out = data_dir / "evidencia.json"
        out.write_text(json.dumps(evidencia, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"evidência:         {out}")

    return 0 if not report.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())