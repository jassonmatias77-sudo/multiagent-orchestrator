"""Testes de integração do orquestrador (pipeline completo + retry)."""
import tempfile
import unittest
from pathlib import Path

from forge import ApprovalGate, MessageBus, Orchestrator
from forge.models import AgentResult, Kind, Task


class TestOrchestratorHappyPath(unittest.TestCase):
    def test_pipeline_completo_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            gate = ApprovalGate(mode="auto", log_path=Path(tmp) / "ap.jsonl")
            orch = Orchestrator(
                bus=MessageBus(), gate=gate, log_path=Path(tmp) / "run.jsonl"
            )
            report = orch.run("rag")
            self.assertEqual(report.errors, [])
            self.assertEqual(report.tasks_done, report.tasks_total)
            self.assertEqual(report.verdict, "approved")
            self.assertGreaterEqual(report.article_chars, 200)
            self.assertEqual(report.retries, 0)
            self.assertGreaterEqual(report.approved_actions, 1)
            # log estruturado gerado
            self.assertTrue((Path(tmp) / "run.jsonl").exists())
            self.assertTrue((Path(tmp) / "ap.jsonl").exists())

    def test_topico_fora_do_corpus_falha_controlada(self):
        orch = Orchestrator()
        report = orch.run("culinária sueca")
        self.assertTrue(any("research falhou" in e for e in report.errors))
        self.assertIsNone(report.review_score)


class _ScriptedReviewer:
    """Revisor que reprova as primeiras N vezes e depois aprova."""

    name = "scripted_reviewer"
    kind = Kind.REVIEW

    def __init__(self, fail_times: int):
        self.remaining = fail_times

    def handle(self, task: Task) -> AgentResult:
        if self.remaining > 0:
            self.remaining -= 1
            return AgentResult(
                True,
                {"score": 0.2, "verdict": "rejected", "checks": {}, "feedback": ["reprovado de teste"]},
            )
        return AgentResult(
            True,
            {"score": 1.0, "verdict": "approved", "checks": {}, "feedback": []},
        )


class TestOrchestratorRetry(unittest.TestCase):
    def _orch_with_scripted_reviewer(self, fail_times: int) -> Orchestrator:
        orch = Orchestrator(gate=ApprovalGate(mode="auto"))
        orch.agents[Kind.REVIEW] = _ScriptedReviewer(fail_times)
        return orch

    def test_reproacao_dispara_retry_ate_aprovar(self):
        orch = self._orch_with_scripted_reviewer(fail_times=1)
        report = orch.run("rag")
        self.assertEqual(report.retries, 1)
        self.assertEqual(report.verdict, "approved")

    def test_reproacao_persistente_esgota_retries(self):
        orch = self._orch_with_scripted_reviewer(fail_times=99)
        report = orch.run("rag")
        self.assertEqual(report.retries, orch.max_retries)
        self.assertTrue(any("persistente" in e for e in report.errors))


class TestApprovalIntegration(unittest.TestCase):
    def test_gate_deny_registra_negacao_no_relatorio(self):
        orch = Orchestrator(gate=ApprovalGate(mode="deny"))
        report = orch.run("rag")
        self.assertEqual(report.denied_actions, 1)
        self.assertIsNone(report.saved_to)
        # pipeline continua: artigo existe mesmo sem salvar
        self.assertGreaterEqual(report.article_chars, 200)


if __name__ == "__main__":
    unittest.main()