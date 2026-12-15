"""Small, reproducible communication-lab simulation scaffold.

This is deliberately a protocol-agnostic first milestone.  It models the
ordered events and run contract that BB84 will use next; it does not claim to
be a BB84 or hardware security implementation.
"""
from __future__ import annotations

import random
from typing import Any, Dict, Optional


def run_basic(*, transmissions: int = 32, channel_error: float = 0.0,
              seed: Optional[int] = 7) -> Dict[str, Any]:
    n = max(1, min(int(transmissions), 4096))
    error = max(0.0, min(float(channel_error), 1.0))
    rng = random.Random(seed)
    sent = [rng.randrange(2) for _ in range(n)]
    received = [b ^ int(rng.random() < error) for b in sent]
    mismatches = sum(a != b for a, b in zip(sent, received))
    events = [
        {"stage": "prepare", "actor": "Alice", "detail": f"Prepared {n} synthetic bits"},
        {"stage": "transmit", "actor": "Channel", "detail": f"Applied {error:.2%} independent bit error probability"},
        {"stage": "measure", "actor": "Bob", "detail": f"Measured {n} received bits"},
        {"stage": "compare", "actor": "Alice ↔ Bob", "detail": f"Compared {n} positions"},
        {"stage": "result", "actor": "Lab", "detail": "Basic communication run complete"},
    ]
    return {
        "schema_version": "communication-run/v1",
        "protocol": "basic-bit-channel",
        "simulation_only": True,
        "seed": seed,
        "config": {"transmissions": n, "channel_error": error},
        "stats": {"sent": n, "received": n, "mismatches": mismatches,
                   "observed_error_rate": mismatches / n},
        "events": events,
        "next_step": "Replace this engine with the validated BB84 backend while preserving this result shape.",
    }
