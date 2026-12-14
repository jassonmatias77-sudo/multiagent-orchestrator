"""Testes do barramento de mensagens."""
import unittest

from forge.bus import MessageBus
from forge.models import Message


class TestMessageBus(unittest.TestCase):
    def test_pub_sub_entrega(self):
        bus = MessageBus()
        recebidas = []
        bus.subscribe("writer", lambda m: recebidas.append(m))
        bus.publish(Message(sender="orchestrator", recipient="writer", subject="t", body={}))
        self.assertEqual(len(recebidas), 1)

    def test_broadcast(self):
        bus = MessageBus()
        vistos = []
        bus.subscribe("*", lambda m: vistos.append(m.subject))
        bus.publish(Message(sender="a", recipient="*", subject="x"))
        self.assertEqual(vistos, ["x"])

    def test_historico_limitado(self):
        bus = MessageBus(max_history=3)
        for i in range(10):
            bus.publish(Message(sender="a", recipient="*", subject=str(i)))
        self.assertEqual(len(bus.history), 3)
        self.assertEqual(bus.history[-1].subject, "9")

    def test_history_for(self):
        bus = MessageBus()
        bus.publish(Message(sender="researcher", recipient="orchestrator", subject="s"))
        self.assertEqual(len(bus.history_for("researcher")), 1)


if __name__ == "__main__":
    unittest.main()