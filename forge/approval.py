"""Portão de aprovação humana para ações sensíveis.

Toda ação classificada como sensível (escrever arquivo, executar comando,
enviar mensagem, apagar) passa por aqui. Cada decisão — aprovada ou negada —
é registrada em JSONL para auditoria.
"""
from __future__ import annotations

import json
import time
from pathlib import Path


class ApprovalGate:
    SENSITIVE_ACTIONS = frozenset(
        {"write_file", "run_command", "send_message", "delete"}
    )

    def __init__(self, mode: str = "auto", log_path: str | Path | None = None) -> None:
        if mode not in ("auto", "deny", "interactive"):
            raise ValueError(f"modo inválido: {mode!r} (use auto|deny|interactive)")
        self.mode = mode
        self.log_path = Path(log_path) if log_path else None
        self.approved = 0
        self.denied = 0

    def is_sensitive(self, action: str) -> bool:
        return action in self.SENSITIVE_ACTIONS

    def request(self, action: str, details: dict) -> bool:
        if not self.is_sensitive(action):
            return True
        if self.mode == "auto":
            decision = True
        elif self.mode == "deny":
            decision = False
        else:  # interactive
            prompt = f"[aprovação] {action} {details} — aprovar? (s/n): "
            try:
                decision = input(prompt).strip().lower() in ("s", "y", "yes")
            except EOFError:
                decision = False
        if decision:
            self.approved += 1
        else:
            self.denied += 1
        self._log(action, details, decision)
        return decision

    def _log(self, action: str, details: dict, decision: bool) -> None:
        if not self.log_path:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": time.time(),
            "action": action,
            "details": details,
            "decision": decision,
            "mode": self.mode,
        }
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")