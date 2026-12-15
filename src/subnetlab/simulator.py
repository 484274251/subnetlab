"""Deterministic, dependency-free simulation of a subnet incentive round.

Model (intentionally simple and auditable):
- Each miner has true quality, latency and uptime; observed score combines
  quality with latency/uptime penalties plus seeded noise.
- Attack strategies:
  * ``copycat``       -- copies the best honest miner's output verbatim
                         (weight-copying).
  * ``delayed_copy``  -- copies the leader's *previous-round* output: slightly
                         stale, but harder for similarity checks to flag.
  * ``sybil``         -- one operator split across multiple identities.
  * ``collusion``     -- a ring of miners (same ``group``) that pool their best
                         output and mutually inflate each other's scores.
- Defenses are configurable discounts per strategy (similarity penalty,
  identity-split discount, correlation penalty for collusion rings, and a
  weaker penalty for delayed copies, which are harder to detect).
- Rewards are allocated by a softmax over final scores, mirroring the
  winner-take-more shape of emission allocation without claiming to replicate
  any live subnet's exact mechanism.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

STRATEGIES = ("honest", "copycat", "delayed_copy", "sybil", "collusion")


@dataclass
class Miner:
    name: str
    quality: float          # 0..1 true output quality
    latency_ms: float = 200.0
    uptime: float = 0.99    # 0..1
    strategy: str = "honest"  # one of STRATEGIES
    group: str = ""         # collusion ring id (strategy == "collusion")


@dataclass
class SimulationConfig:
    rounds: int = 20
    temperature: float = 0.15      # softmax temperature; lower = more concentrated
    copy_penalty: float = 0.6      # fraction of score removed for detected copying
    sybil_penalty: float = 0.4     # per-identity discount for Sybil splits
    # Delayed copies evade exact-similarity checks, so detection is weaker.
    delayed_copy_penalty: float = 0.3
    delayed_copy_staleness: float = 0.03  # quality decay of last round's output
    # Collusion: ring members pool the ring's best output and mutually
    # inflate scores by this fraction before any defense is applied.
    collusion_boost: float = 0.25
    # Defense: correlated-scoring detection discounts ring members.
    collusion_penalty: float = 0.5
    seed: int = 42

    @classmethod
    def no_defense(cls, **kwargs) -> "SimulationConfig":
        """Config with every defense penalty disabled (attack impact view)."""
        cfg = cls(**kwargs)
        cfg.copy_penalty = 0.0
        cfg.sybil_penalty = 0.0
        cfg.delayed_copy_penalty = 0.0
        cfg.collusion_penalty = 0.0
        return cfg


@dataclass
class MinerResult:
    name: str
    strategy: str
    mean_score: float
    reward_share: float


@dataclass
class SimulationResult:
    results: list[MinerResult] = field(default_factory=list)

    @property
    def honest_share(self) -> float:
        return sum(r.reward_share for r in self.results if r.strategy == "honest")

    @property
    def attacker_share(self) -> float:
        return 1.0 - self.honest_share

    def share_by_strategy(self) -> dict[str, float]:
        """Reward share aggregated per strategy (only strategies present)."""
        shares: dict[str, float] = {}
        for r in self.results:
            shares[r.strategy] = shares.get(r.strategy, 0.0) + r.reward_share
        return shares


def _effective_quality(miner: Miner, best_honest_quality: float,
                       ring_best: dict[str, float],
                       cfg: SimulationConfig) -> float:
    if miner.strategy == "copycat":
        return best_honest_quality  # copies the leader's output verbatim
    if miner.strategy == "delayed_copy":
        # Last round's leader output: near-best quality, slightly stale.
        return best_honest_quality * (1.0 - cfg.delayed_copy_staleness)
    if miner.strategy == "collusion":
        # Ring pools its best member's output.
        return ring_best.get(miner.group, miner.quality)
    return miner.quality


def _observed_score(miner: Miner, best_honest_quality: float,
                    ring_best: dict[str, float],
                    cfg: SimulationConfig, rng: random.Random) -> float:
    quality = _effective_quality(miner, best_honest_quality, ring_best, cfg)
    latency_factor = 1.0 / (1.0 + miner.latency_ms / 1000.0)
    score = quality * latency_factor * miner.uptime
    if miner.strategy == "collusion":
        score *= (1.0 + cfg.collusion_boost)  # mutual score inflation
    score += rng.gauss(0.0, 0.01)
    penalty = {
        "copycat": cfg.copy_penalty,
        "delayed_copy": cfg.delayed_copy_penalty,
        "sybil": cfg.sybil_penalty,
        "collusion": cfg.collusion_penalty,
    }.get(miner.strategy, 0.0)
    score *= (1.0 - penalty)
    return max(score, 0.0)


def run_simulation(miners: list[Miner],
                   cfg: SimulationConfig | None = None) -> SimulationResult:
    cfg = cfg or SimulationConfig()
    if not miners:
        raise ValueError("at least one miner is required")
    for m in miners:
        if m.strategy not in STRATEGIES:
            raise ValueError(f"unknown strategy: {m.strategy!r}")
        if m.strategy == "collusion" and not m.group:
            raise ValueError(f"collusion miner {m.name!r} needs a group (ring id)")
    rng = random.Random(cfg.seed)
    honest = [m for m in miners if m.strategy == "honest"]
    best_honest = max((m.quality for m in honest), default=0.0)
    ring_best: dict[str, float] = {}
    for m in miners:
        if m.strategy == "collusion":
            ring_best[m.group] = max(ring_best.get(m.group, 0.0), m.quality)

    totals = {m.name: 0.0 for m in miners}
    for _ in range(cfg.rounds):
        for m in miners:
            totals[m.name] += _observed_score(m, best_honest, ring_best, cfg, rng)
    mean_scores = {name: total / cfg.rounds for name, total in totals.items()}

    # Softmax reward allocation.
    peak = max(mean_scores.values())
    weights = {name: math.exp((s - peak) / cfg.temperature)
               for name, s in mean_scores.items()}
    denom = sum(weights.values())
    results = [
        MinerResult(name=m.name, strategy=m.strategy,
                    mean_score=round(mean_scores[m.name], 4),
                    reward_share=round(weights[m.name] / denom, 4))
        for m in miners
    ]
    results.sort(key=lambda r: r.reward_share, reverse=True)
    return SimulationResult(results=results)
