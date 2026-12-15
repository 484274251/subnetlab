import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from subnetlab import (  # noqa: E402
    Miner,
    SimulationConfig,
    render_html_report,
    run_simulation,
    write_html_report,
)


def demo_miners():
    return [
        Miner("honest-alpha", quality=0.92, latency_ms=180),
        Miner("honest-beta", quality=0.85, latency_ms=240),
        Miner("copycat-1", quality=0.40, latency_ms=120, strategy="copycat"),
        Miner("delayed-1", quality=0.45, latency_ms=130, strategy="delayed_copy"),
        Miner("sybil-a", quality=0.70, latency_ms=200, strategy="sybil"),
        Miner("ring-1", quality=0.72, latency_ms=190,
              strategy="collusion", group="ring-a"),
        Miner("ring-2", quality=0.55, latency_ms=210,
              strategy="collusion", group="ring-a"),
    ]


class TestSimulation(unittest.TestCase):
    def test_shares_sum_to_one(self):
        miners = [Miner("a", 0.9), Miner("b", 0.8)]
        result = run_simulation(miners)
        self.assertAlmostEqual(sum(r.reward_share for r in result.results), 1.0, places=3)

    def test_defense_reduces_attacker_share(self):
        miners = [Miner("honest", 0.9, latency_ms=200),
                  Miner("copy", 0.3, latency_ms=100, strategy="copycat")]
        defended = run_simulation(miners, SimulationConfig())
        undefended = run_simulation(miners, SimulationConfig.no_defense())
        self.assertLess(defended.attacker_share, undefended.attacker_share)

    def test_empty_rejected(self):
        with self.assertRaises(ValueError):
            run_simulation([])

    def test_unknown_strategy_rejected(self):
        with self.assertRaises(ValueError):
            run_simulation([Miner("x", 0.5, strategy="teleport")])

    def test_collusion_requires_group(self):
        with self.assertRaises(ValueError):
            run_simulation([Miner("honest", 0.9),
                            Miner("ring", 0.5, strategy="collusion")])

    def test_collusion_ring_profits_undefended_and_defense_cuts_it(self):
        miners = demo_miners()
        undefended = run_simulation(miners, SimulationConfig.no_defense())
        defended = run_simulation(miners, SimulationConfig())
        self.assertGreater(undefended.share_by_strategy()["collusion"], 0.10)
        self.assertLess(defended.share_by_strategy()["collusion"],
                        undefended.share_by_strategy()["collusion"])
        self.assertLess(defended.attacker_share, undefended.attacker_share)

    def test_delayed_copy_beats_own_quality_and_defense_cuts_it(self):
        # A weak miner copying the leader's stale output earns far more than
        # its own quality would; the (weaker) delayed-copy penalty cuts it.
        miners = [Miner("honest", 0.92, latency_ms=180),
                  Miner("honest-2", 0.85, latency_ms=240),
                  Miner("delayed", 0.45, latency_ms=130, strategy="delayed_copy"),
                  Miner("weak-honest", 0.45, latency_ms=130)]
        undefended = run_simulation(miners, SimulationConfig.no_defense())
        defended = run_simulation(miners, SimulationConfig())
        shares = {r.name: r.reward_share for r in undefended.results}
        self.assertGreater(shares["delayed"], shares["weak-honest"] * 2)
        self.assertLess(defended.share_by_strategy()["delayed_copy"],
                        undefended.share_by_strategy()["delayed_copy"])

    def test_share_by_strategy_sums_to_one(self):
        result = run_simulation(demo_miners())
        self.assertAlmostEqual(sum(result.share_by_strategy().values()), 1.0, places=3)

    def test_deterministic_same_seed(self):
        a = run_simulation(demo_miners(), SimulationConfig(seed=7))
        b = run_simulation(demo_miners(), SimulationConfig(seed=7))
        self.assertEqual([(r.name, r.reward_share) for r in a.results],
                         [(r.name, r.reward_share) for r in b.results])


class TestReport(unittest.TestCase):
    def test_html_report_contains_comparison(self):
        miners = demo_miners()
        undefended = run_simulation(miners, SimulationConfig.no_defense())
        defended = run_simulation(miners, SimulationConfig())
        page = render_html_report(undefended, defended)
        self.assertIn("<!DOCTYPE html>", page)
        self.assertIn(f"{undefended.attacker_share:.2%}", page)
        self.assertIn(f"{defended.attacker_share:.2%}", page)
        self.assertIn("collusion", page)
        self.assertIn("delayed_copy", page)

    def test_write_html_report_creates_file(self):
        miners = demo_miners()
        undefended = run_simulation(miners, SimulationConfig.no_defense())
        defended = run_simulation(miners, SimulationConfig())
        with tempfile.TemporaryDirectory() as tmp:
            out = write_html_report(undefended, defended, Path(tmp) / "r.html")
            self.assertTrue(out.exists())
            self.assertIn("SubnetLab", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
