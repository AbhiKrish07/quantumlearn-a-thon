"""Ground-truth checker: the simulator decides whether a model-written circuit is correct. Used for dataset filtering, eval, and RL-style rewards."""
import sys, os, json, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim, algorithms as A

def check(spec, circuit):
    """spec: {"kind": ghz|bell|basis|plus|grover|qft|swap, ...}. returns dict(valid, correct, cnots, reason)."""
    errs = sim.validate(circuit) if isinstance(circuit, dict) else ["not a dict"]
    if errs: return dict(valid=False, correct=False, cnots=None, reason="; ".join(errs)[:120])
    n = spec["n"]
    if circuit["n"] != n: return dict(valid=True, correct=False, cnots=sim.stats(circuit)["cnot_count"], reason=f"wrong n {circuit['n']}")
    if spec.get("linear"):
        try:
            if sim.stats(sim.transpile_linear(circuit))["swaps"]: return dict(valid=True, correct=False, cnots=sim.stats(circuit)["cnot_count"], reason="needs SWAPs on linear map")
        except ValueError: return dict(valid=True, correct=False, cnots=None, reason="cannot route")
    p = np.abs(sim.statevector(circuit)) ** 2; k = spec["kind"]
    if k in ("ghz", "bell"): ok = p[0] + p[-1] > 0.99 and abs(p[0] - p[-1]) < 0.02
    elif k == "basis": ok = p[int(spec["bits"], 2)] > 0.99
    elif k == "plus": ok = np.allclose(p, 1 / len(p), atol=1e-3)
    elif k == "grover": ok = p[int(spec["marked"], 2)] >= 0.9 * max(p.max(), 1e-9) and p[int(spec["marked"], 2)] > 0.85
    elif k == "qft": ref = A.qft(n); ok = sim.fidelity_same(circuit, ref) > 0.999
    elif k == "swap": a, b = spec["a"], spec["b"]; init = {"n": n, "gates": [{"g": "x", "q": [a]}]}; t = {"n": n, "gates": init["gates"] + circuit["gates"]}; bits = ["0"] * n; bits[b] = "1"; ok = np.abs(sim.statevector(t))[int("".join(bits), 2)] ** 2 > 0.99
    else: ok = False
    return dict(valid=True, correct=bool(ok), cnots=sim.stats(circuit)["cnot_count"], reason="" if ok else "wrong state")
