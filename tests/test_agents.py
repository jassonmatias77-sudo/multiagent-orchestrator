"""Testes dos agentes especializados (modo determinístico offline)."""
import tempfile
import unittest
from pathlib import Path

from forge.agents.researcher import ResearcherAgent
from forge.agents.reviewer import ReviewerAgent
from forge.agents.writer import WriterAgent
from forge.approval import ApprovalGate
from forge.models import Kind, Task


def _task(kind: Kind, payload: dict) -> Task:
    return Task(id="t" * 12, kind=kind, payload=payload)


class TestResearcher(unittest.TestCase):
    def test_topico_conhecido_retorna_fatos(self):
        r = ResearcherAgent().handle(_task(Kind.RESEARCH, {"topic": "o que é RAG?"}))
        self.assertTrue(r.ok)
        self.assertGreaterEqual(len(r.data["facts"]), 3)
        self.assertTrue(all("source" in f for f in r.data["facts"]))

    def test_topico_desconhecido_falha_clara(self):
        r = ResearcherAgent().handle(_task(Kind.RESEARCH, {"topic": "culinária sueca"}))
        self.assertFalse(r.ok)
        self.assertIn("corpus", r.error.lower())

    def test_determinismo(self):
        a = ResearcherAgent().handle(_task(Kind.RESEARCH, {"topic": "ml"}))
        b = ResearcherAgent().handle(_task(Kind.RESEARCH, {"topic": "ml"}))
        self.assertEqual(a.data["facts"], b.data["facts"])


class TestWriter(unittest.TestCase):
    def _facts(self):
        return ResearcherAgent().handle(_task(Kind.RESEARCH, {"topic": "rag"})).data["facts"]

    def test_artigo_tem_secoes_e_fontes(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = WriterAgent(gate=ApprovalGate(mode="auto"), out_dir=tmp)
            r = w.handle(_task(Kind.WRITE, {"topic": "RAG", "facts": self._facts()}))
            self.assertTrue(r.ok)
            self.assertIn("## Introdução", r.data["article"])
            self.assertIn("## Conclusão", r.data["article"])
            self.assertIsNotNone(r.data["saved_to"])
            self.assertTrue(Path(r.data["saved_to"]).exists())

    def test_negacao_do_gate_nao_salva_mas_nao_bloqueia(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = WriterAgent(gate=ApprovalGate(mode="deny"), out_dir=tmp)
            r = w.handle(_task(Kind.WRITE, {"topic": "RAG", "facts": self._facts()}))
            self.assertTrue(r.ok)
            self.assertTrue(r.data["write_denied"])
            self.assertIsNone(r.data["saved_to"])

    def test_sem_fatos_falha(self):
        w = WriterAgent()
        r = w.handle(_task(Kind.WRITE, {"topic": "x"}))
        self.assertFalse(r.ok)


class TestReviewer(unittest.TestCase):
    def test_artigo_bom_aprovado(self):
        facts = ResearcherAgent().handle(_task(Kind.RESEARCH, {"topic": "rag"})).data["facts"]
        article = WriterAgent().handle(_task(Kind.WRITE, {"topic": "RAG", "facts": facts})).data["article"]
        r = ReviewerAgent().handle(_task(Kind.REVIEW, {"article": article}))
        self.assertTrue(r.ok)
        self.assertEqual(r.data["verdict"], "approved")
        self.assertEqual(r.data["score"], 1.0)

    def test_artigo_placeholder_reprovado(self):
        r = ReviewerAgent().handle(_task(Kind.REVIEW, {"article": "TODO Lorem ipsum"}))
        self.assertEqual(r.data["verdict"], "rejected")
        self.assertLess(r.data["score"], 0.7)
        self.assertTrue(len(r.data["feedback"]) > 0)


if __name__ == "__main__":
    unittest.main()