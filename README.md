# SubnetLab — Incentive-Mechanism Simulator & Attack Tester for Bittensor Subnets

**HackQuest 2026 Bittensor Global Hackathon · Track 2: Developer Tools & Infrastructure**

Subnet owners design scoring rules blind: they only learn whether weight-copying,
Sybil splits or collusion pay off *after* emissions start flowing. SubnetLab lets
you simulate an incentive round locally, inject known attacks, and measure how
much reward honest miners keep — before deploying anything on-chain.

## Quick start (no dependencies, Python 3.10+)

```bash
PYTHONPATH=src python3 -m subnetlab.cli                # defenses on
PYTHONPATH=src python3 -m subnetlab.cli --no-defense   # attacks unpenalized
PYTHONPATH=src python3 -m subnetlab.cli --report examples/demo_report.html
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Demo result (seeded, reproducible)

Demo population: 3 honest miners vs 6 attackers (1 copycat, 1 delayed copy,
2 Sybil identities, a 2-member collusion ring). Same miners, same seed — only
the defense penalties differ:

| Scenario | Honest share | Attacker share |
|---|---|---|
| Defenses off | 31.05% | **68.95%** |
| Defenses on | **79.54%** | 20.46% |

Attacker share by strategy (defenses off → on): collusion ring 25.24% → 5.38%,
weight-copying 19.43% → 1.95%, delayed copying 15.93% → 8.57%, Sybil split
8.35% → 4.56%. Delayed copying is the hardest attack to suppress, because
stale copies evade exact-similarity checks — exactly the kind of residual risk
a subnet owner should see before launch.

`examples/demo_report.html` is a self-contained visual report (no JavaScript,
no external assets) comparing reward share by strategy and per miner, defenses
off vs on.

## Attack strategies modeled

| Strategy | How it works in the model |
|---|---|
| `copycat` | Mirrors the best honest miner's output verbatim (weight-copying). |
| `delayed_copy` | Copies the leader's *previous-round* output: slightly stale (`delayed_copy_staleness`), but similarity detection is weaker. |
| `sybil` | One operator split across multiple identities, each collecting rewards. |
| `collusion` | A ring (shared `group`) pools its best member's output and mutually inflates scores (`collusion_boost`). |

## Defenses modeled

Each defense is a configurable score discount in `SimulationConfig`, so subnet
owners can tune detection strength and see the residual attacker share:

- `copy_penalty` (0.6) — similarity-based discount for detected copying.
- `delayed_copy_penalty` (0.3) — weaker, because stale copies are harder to flag.
- `sybil_penalty` (0.4) — per-identity discount for identity splits.
- `collusion_penalty` (0.5) — correlated-scoring discount for ring members.

`SimulationConfig.no_defense()` disables all penalties for the attack-impact view.

## Architecture

```
src/subnetlab/
  simulator.py   Miner / SimulationConfig / run_simulation (pure stdlib)
  report.py      render_html_report / write_html_report (standalone HTML)
  cli.py         demo population + --no-defense / --rounds / --report flags
tests/
  test_simulator.py   11 unit tests (allocation, each attack/defense pair,
                      determinism, report rendering)
examples/
  demo_report.html    generated attack-impact report
```

Model details: each miner has true quality, latency and uptime; observed score
combines effective quality (after attack behavior) with latency/uptime factors
plus seeded noise, then the strategy's defense discount. Rewards allocate by
softmax over mean scores (`temperature` controls concentration), mirroring the
winner-take-more shape of emission allocation. This is an auditable model, not
a replica of any live subnet's exact mechanism — the point is comparing
mechanism variants under identical conditions.

Library use:

```python
from subnetlab import Miner, SimulationConfig, run_simulation, write_html_report

miners = [
    Miner("honest-1", quality=0.92, latency_ms=180),
    Miner("ring-1", quality=0.72, strategy="collusion", group="ring-a"),
    Miner("ring-2", quality=0.55, strategy="collusion", group="ring-a"),
]
undefended = run_simulation(miners, SimulationConfig.no_defense())
defended = run_simulation(miners, SimulationConfig())
print(defended.honest_share, defended.share_by_strategy())
write_html_report(undefended, defended, "report.html")
```

## Roadmap to submission (deadline 2027-01-12 23:59 UTC+8)

1. ✅ Core simulator: copycat / delayed-copy / Sybil / collusion attacks + defenses
2. ✅ HTML attack-impact report export
3. Pluggable scoring functions + JSON scenario files
4. Optional read-only metagraph import to seed realistic miner distributions
5. Demo video + pitch deck

## Disclosure

Built from scratch during the hackathon window (started 2026-12-15), with
AI-assisted development. No pre-existing project code. MIT license intended
for the public repo.
