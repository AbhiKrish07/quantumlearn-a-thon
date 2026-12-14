"""Circuit builders for named algorithms. Deterministic, verified by tests/analysis, used both by the circuit agent and experiments."""
from __future__ import annotations
import math, numpy as np
import sim

def grover(n, marked, iters=None):
    N = 2 ** n; marked = marked if isinstance(marked, str) else format(marked, f"0{n}b")
    assert len(marked) == n and n >= 2
    k = iters if iters is not None else max(1, round(math.pi / 4 * math.sqrt(N)))
    g = [{"g": "h", "q": [i]} for i in range(n)]; qs = list(range(n))
    flips = [{"g": "x", "q": [i]} for i, b in enumerate(marked) if b == "0"]
    mcz = {"g": "mcz", "q": qs}
    for _ in range(k):
        g += flips + [mcz] + flips                                    # oracle: phase-flip |marked>
        g += [{"g": "h", "q": [i]} for i in qs] + [{"g": "x", "q": [i]} for i in qs] + [mcz] + \
             [{"g": "x", "q": [i]} for i in qs] + [{"g": "h", "q": [i]} for i in qs]   # diffusion
    return {"n": n, "gates": g}

def qft(n):
    g = []
    for i in range(n):
        g.append({"g": "h", "q": [i]})
        for j in range(i + 1, n): g.append({"g": "cp", "q": [j, i], "theta": math.pi / 2 ** (j - i)})
    g += [{"g": "swap", "q": [i, n - 1 - i]} for i in range(n // 2)]
    return {"n": n, "gates": g}

def bell(): return sim.ghz(2)

def vqc(n, layers, params):
    """Hardware-efficient ansatz: [RY RZ per qubit, CZ ladder] x layers. len(params)=2*n*layers."""
    g, k = [], 0
    for _ in range(layers):
        for q in range(n): g.append({"g": "ry", "q": [q], "theta": float(params[k])}); g.append({"g": "rz", "q": [q], "theta": float(params[k + 1])}); k += 2
        g += [{"g": "cz", "q": [q, q + 1]} for q in range(n - 1)]
    return {"n": n, "gates": g}

def n_params(n, layers): return 2 * n * layers

def build(kind, n=3, marked=None, iters=None, layers=2):
    if kind == "ghz": return sim.ghz(n)
    if kind == "bell": return bell()
    if kind == "grover": return grover(n, marked or "1" * n, iters)
    if kind == "qft": return qft(n)
    if kind == "vqc": return vqc(n, layers, np.random.default_rng(0).uniform(0, 2 * math.pi, n_params(n, layers)))
    raise ValueError(kind)
