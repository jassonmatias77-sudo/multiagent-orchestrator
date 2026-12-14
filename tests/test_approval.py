"""Testes do portão de aprovação humana."""
import json
import tempfile
import unittest
from pathlib import Path

from forge.approval import ApprovalGate


class TestApprovalGate(unittest.TestCase):
    def test_acao_inofensiva_passa_sem_gate(self):
        gate = ApprovalGate(mode="deny")
        self.assertTrue(gate.request("read_doc", {}))

    def test_modo_auto_aprova_sensivel(self):
        gate = ApprovalGate(mode="auto")
        self.assertTrue(gate.request("write_file", {"path": "x.md"}))
        self.assertEqual(gate.approved, 1)

    def test_modo_deny_rejeita_acao_sensivel(self):
        gate = ApprovalGate(mode="deny")
        self.assertFalse(gate.request("run_command", {"cmd": "rm -rf /"}))
        self.assertEqual(gate.denied, 1)

    def test_decisoes_vao_para_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "approvals.jsonl"
            gate = ApprovalGate(mode="auto", log_path=log)
            gate.request("write_file", {"path": "a.md"})
            gate.request("send_message", {"to": "x"})
            linhas = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(linhas), 2)
            self.assertTrue(all(l["decision"] for l in linhas))

    def test_modo_invalido_rejeitado(self):
        with self.assertRaises(ValueError):
            ApprovalGate(mode="nem- sei")


if __name__ == "__main__":
    unittest.main()