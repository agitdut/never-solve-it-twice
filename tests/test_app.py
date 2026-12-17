import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402


class TestNeverSolveItTwice(unittest.TestCase):
    def test_evaluation_reuses_every_repeat(self):
        result = app.run_evaluation()
        self.assertEqual(result["tickets"], 36)
        self.assertEqual(result["cold_solves"], 12)
        self.assertEqual(result["reused"], 20)
        self.assertEqual(result["escalated"], 4)
        self.assertEqual(result["near_miss_total"], 6)
        self.assertEqual(result["near_miss_wrong_reuse"], 0)
        self.assertEqual(result["unknown_escalated"], 4)
        self.assertEqual(result["correct_case_rate"], 1.0)
        self.assertLess(result["avg_steps_repeat_with_memory"], result["avg_steps_first_solve"])
        self.assertGreater(result["repeat_steps_saved_vs_no_memory"], 0)

    def test_search_before_solving_and_cross_agent_handoff(self):
        memory = app.LocalMemory()
        a = app.SupportAgent("agent-a", memory)
        b = app.SupportAgent("agent-b", memory)
        cold = a.handle(app.Ticket("X-1", "rina", "webhook deliveries timing out, provider retries"))
        warm = b.handle(app.Ticket("X-2", "bimo", "webhook endpoint ack too late, delivery timeout retries"))
        self.assertEqual(cold.mode, "solved-and-learned")
        self.assertEqual(warm.mode, "reused")  # learned by A, reused by B
        self.assertLess(warm.steps, cold.steps)

    def test_failed_fix_is_demoted_not_repeated(self):
        memory = app.LocalMemory()
        agent = app.SupportAgent("agent-a", memory)
        agent.handle(app.Ticket("X-1", "rina", "webhook deliveries timing out, provider retries"))
        before = memory.context_search("webhook timeout delivery retry")[0][0]
        app.AuditorAgent(memory).confirm("webhook-timeout", worked=False)
        after = memory.context_search("webhook timeout delivery retry")[0][0]
        self.assertLess(after, before)

    def test_unknown_ticket_escalates_instead_of_guessing(self):
        memory = app.LocalMemory()
        agent = app.SupportAgent("agent-a", memory)
        outcome = agent.handle(app.Ticket("X-9", "rina", "the office printer smells like toast"))
        self.assertEqual(outcome.mode, "escalated")


if __name__ == "__main__":
    unittest.main()
