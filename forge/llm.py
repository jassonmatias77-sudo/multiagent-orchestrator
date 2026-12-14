"""Adaptador opcional para Ollama (LLM local).

O núcleo do projeto NÃO depende de LLM: sem este adaptador (ou com ele
inacessível), os agentes rodam em modo determinístico offline. Isso mantém
testes reprodutíveis e uma demonstração verificável sem GPU nem rede.
"""
from __future__ import annotations

import json
import urllib.request


class OllamaClient:
    def __init__(
        self,
        url: str = "http://localhost:11434",
        model: str = "llama3.2",
        timeout: int = 60,
    ) -> None:
        self.url = url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def available(self) -> bool:
        try:
            req = urllib.request.Request(f"{self.url}/api/tags")
            with urllib.request.urlopen(req, timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False

    def complete(self, prompt: str) -> str | None:
        """Devolve a resposta do modelo ou None em qualquer falha."""
        payload = json.dumps(
            {"model": self.model, "prompt": prompt, "stream": False}
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self.url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                doc = json.loads(resp.read().decode("utf-8"))
            text = doc.get("response", "").strip()
            return text or None
        except Exception:
            return None