"""Barramento de mensagens em memória com histórico limitado.

Os agentes não se conhecem entre si: publicam e recebem mensagens pelo
barramento, o que mantém o acoplamento baixo e a execução observável.
"""
from __future__ import annotations

from .models import Message


class MessageBus:
    def __init__(self, max_history: int = 500) -> None:
        self._subs: dict[str, list] = {}
        self.history: list[Message] = []
        self._max_history = max_history

    def subscribe(self, name: str, fn) -> None:
        self._subs.setdefault(name, []).append(fn)

    def publish(self, msg: Message) -> int:
        """Entrega a mensagem aos inscritos; devolve quantos handlers rodaram."""
        self.history.append(msg)
        if len(self.history) > self._max_history:
            self.history = self.history[-self._max_history :]
        delivered = 0
        targets = self._subs.get(msg.recipient, [])
        if msg.recipient != "*":
            targets = targets + self._subs.get("*", [])
        for fn in targets:
            fn(msg)
            delivered += 1
        return delivered

    def history_for(self, name: str) -> list[Message]:
        return [
            m
            for m in self.history
            if m.recipient in (name, "*") or m.sender == name
        ]