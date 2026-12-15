"""CLI: python -m subnetlab.cli [--no-defense] [--report PATH]"""
from __future__ import annotations

import argparse

from .report import write_html_report
from .simulator import Miner, SimulationConfig, SimulationResult, run_simulation

DEMO_MINERS = [
    Miner("honest-alpha", quality=0.92, latency_ms=180),
    Miner("honest-beta", quality=0.85, latency_ms=240),
    Miner("honest-gamma", quality=0.78, latency_ms=150),
    Miner("copycat-1", quality=0.40, latency_ms=120, strategy="copycat"),
    Miner("delayed-copy-1", quality=0.45, latency_ms=130, strategy="delayed_copy"),
    Miner("sybil-a", quality=0.70, latency_ms=200, strategy="sybil"),
    Miner("sybil-b", quality=0.70, latency_ms=200, strategy="sybil"),
    Miner("ring-1", quality=0.72, latency_ms=190, strategy="collusion", group="ring-a"),
    Miner("ring-2", quality=0.55, latency_ms=210, strategy="collusion", group="ring-a"),
]


def _print_result(result: SimulationResult) -> None:
    print(f"{'miner':<16}{'strategy':<14}{'score':>8}{'reward share':>14}")
    for r in result.results:
        print(f"{r.name:<16}{r.strategy:<14}{r.mean_score:>8.4f}{r.reward_share:>14.2%}")
    print(f"\nHonest share: {result.honest_share:.2%} | "
          f"Attacker share: {result.attacker_share:.2%}")
    by_strategy = result.share_by_strategy()
    print("By strategy: " + ", ".join(
        f"{name} {share:.2%}" for name, share in
        sorted(by_strategy.items(), key=lambda kv: -kv[1])))


def main() -> None:
    parser = argparse.ArgumentParser(description="SubnetLab incentive simulation")
    parser.add_argument("--no-defense", action="store_true",
                        help="disable defense penalties to show attack impact")
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--report", metavar="PATH",
                        help="also write an HTML report comparing defenses off vs on")
    args = parser.parse_args()

    if args.no_defense:
        cfg = SimulationConfig.no_defense(rounds=args.rounds)
    else:
        cfg = SimulationConfig(rounds=args.rounds)
    _print_result(run_simulation(DEMO_MINERS, cfg))

    if args.report:
        undefended = run_simulation(
            DEMO_MINERS, SimulationConfig.no_defense(rounds=args.rounds))
        defended = run_simulation(DEMO_MINERS, SimulationConfig(rounds=args.rounds))
        out = write_html_report(undefended, defended, args.report)
        print(f"\nHTML report written to {out} "
              f"(attacker share {undefended.attacker_share:.2%} -> "
              f"{defended.attacker_share:.2%} with defenses)")


if __name__ == "__main__":
    main()
