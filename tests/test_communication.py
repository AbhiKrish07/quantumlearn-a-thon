import unittest

from communication import run_basic


class CommunicationScaffoldTests(unittest.TestCase):
    def test_seed_replays_identically(self):
        self.assertEqual(run_basic(transmissions=64, channel_error=.1, seed=7),
                         run_basic(transmissions=64, channel_error=.1, seed=7))

    def test_result_exposes_problem_statement_flow(self):
        result = run_basic(transmissions=16, seed=3)
        self.assertEqual(result["protocol"], "basic-bit-channel")
        self.assertTrue(result["simulation_only"])
        self.assertEqual([e["stage"] for e in result["events"]],
                         ["prepare", "transmit", "measure", "compare", "result"])


if __name__ == "__main__":
    unittest.main()
