"""Exact statevector simulator + trajectory noise + linear-coupling transpiler. numpy only."""
from __future__ import annotations
import numpy as np, math

I2 = np.eye(2, dtype=complex)
G1 = {"h": np.array([[1, 1], [1, -1]]) / math.sqrt(2), "x": np.array([[0, 1], [1, 0]], dtype=complex),
      "y": np.array([[0, -1j], [1j, 0]]), "z": np.diag([1, -1]).astype(complex), "s": np.diag([1, 1j]), "t": np.diag([1, np.exp(1j * math.pi / 4)]),
      "sdg": np.diag([1, -1j]), "tdg": np.diag([1, np.exp(-1j * math.pi / 4)]), "id": I2}
def rot(g, th):
    c, s = math.cos(th / 2), math.sin(th / 2)
    return {"rx": np.array([[c, -1j * s], [-1j * s, c]]), "ry": np.array([[c, -s], [s, c]], dtype=complex),
            "rz": np.diag([np.exp(-1j * th / 2), np.exp(1j * th / 2)])}[g]
ONE = set(G1) | {"rx", "ry", "rz"}; TWO = {"cx", "cz", "swap", "cp"}; THREE = {"ccx", "ccz"}; MULTI = {"mcz"}; MAX_Q = 8
CX = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]], dtype=complex)
CZ = np.diag([1, 1, 1, -1]).astype(complex)
SW = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=complex)
CCX = np.eye(8, dtype=complex); CCX[[6, 7]] = CCX[[7, 6]]
CCZ = np.diag([1] * 7 + [-1]).astype(complex)

def validate(c):
    if not isinstance(c, dict): return ["circuit must be an object"]
    errs, n = [], c.get("n", 0)
    if type(n) is not int or not 1 <= n <= MAX_Q: return [f"n must be 1..{MAX_Q}"]
    gates = c.get("gates")
    if not isinstance(gates, list) or len(gates) > 2048: return ["gates must be a list of at most 2048 gates"]
    for i, g in enumerate(gates):
        if not isinstance(g, dict): errs.append(f"gate {i}: must be an object"); continue
        name, q = str(g.get("g", "")).lower(), g.get("q", [])
        if not isinstance(q, list) or any(type(x) is not int for x in q): errs.append(f"gate {i}: qubits must be integer indices"); continue
        if name not in ONE | TWO | THREE | MULTI: errs.append(f"gate {i}: unknown '{name}'"); continue
        want = 1 if name in ONE else 2 if name in TWO else 3 if name in THREE else None
        if (want and len(q) != want) or (name == "mcz" and len(q) < 2) or any((not isinstance(x, int)) or not 0 <= x < n for x in q) or len(set(q)) != len(q): errs.append(f"gate {i}: bad qubits {q}")
        if name in ("rx", "ry", "rz", "cp") and (type(g.get("theta")) not in (int, float) or not math.isfinite(g["theta"])): errs.append(f"gate {i}: {name} needs finite numeric theta (radians)")
    return errs

def _applyk(psi, U, qs, n):
    k = len(qs); psi = psi.reshape([2] * n); U = U.reshape([2] * (2 * k))
    psi = np.moveaxis(np.tensordot(U, psi, axes=(list(range(k, 2 * k)), qs)), list(range(k)), qs); return psi.reshape(-1)
def _apply1(psi, U, q, n): return _applyk(psi, U, [q], n)

def apply_gate(psi, g, n):
    name, q = g["g"].lower(), g["q"]
    if name in G1: return _applyk(psi, G1[name], q, n)
    if name in ("rx", "ry", "rz"): return _applyk(psi, rot(name, g["theta"]), q, n)
    if name == "cp": return _applyk(psi, np.diag([1, 1, 1, np.exp(1j * g["theta"])]), q, n)
    if name == "mcz":
        t = psi.reshape([2] * n).copy(); idx = [slice(None)] * n
        for x in q: idx[x] = 1
        t[tuple(idx)] *= -1; return t.reshape(-1)
    return _applyk(psi, {"cx": CX, "cz": CZ, "swap": SW, "ccx": CCX, "ccz": CCZ}[name], q, n)

def statevector(c, upto=None):
    n = c["n"]; psi = np.zeros(2 ** n, dtype=complex); psi[0] = 1
    for g in c["gates"][:upto]: psi = apply_gate(psi, g, n)
    return psi

def bloch(psi, n):
    t = psi.reshape([2] * n); out = []
    for q in range(n):
        m = np.moveaxis(t, q, 0).reshape(2, -1); rho = m @ m.conj().T
        out.append([float(2 * rho[0, 1].real), float(2 * rho[1, 0].imag), float(np.real(rho[0, 0] - rho[1, 1]))])
    return out

def entropy_per_qubit(bl):
    out = []
    for v in bl:
        r = min(1.0, math.sqrt(sum(x * x for x in v))); p = [(1 + r) / 2, (1 - r) / 2]
        out.append(float(-sum(x * math.log2(x) for x in p if x > 1e-12)))
    return out

PAULI = [G1["x"], G1["y"], G1["z"]]
def run_shots(c, shots=1024, noise=0.0, readout=0.0, seed=None, noise2=None, trajectory_limit=300):
    """Random Pauli errors per gate/qubit; noise2 applies to multi-qubit gates.

    A finite trajectory_limit reuses noise trajectories for a fast approximation.
    Pass None for an independent noise trajectory for every measurement shot.
    """
    if type(shots) is not int or shots < 1: raise ValueError("shots must be a positive integer")
    if trajectory_limit is not None and (type(trajectory_limit) is not int or trajectory_limit < 1): raise ValueError("trajectory_limit must be positive or None")
    rng = np.random.default_rng(seed); n = c["n"]; counts = {}; noise2 = noise if noise2 is None else noise2
    if noise <= 0 and noise2 <= 0:
        p = np.abs(statevector(c)) ** 2; p /= p.sum(); samples = rng.choice(len(p), size=shots, p=p)
    else:
        traj = shots if trajectory_limit is None else min(shots, trajectory_limit)
        samples = []; base, extra = divmod(shots, traj)
        for i in range(traj):
            psi = np.zeros(2 ** n, dtype=complex); psi[0] = 1
            for g in c["gates"]:
                psi = apply_gate(psi, g, n); pr = noise if len(g["q"]) == 1 else noise2
                for q in g["q"]:
                    if rng.random() < pr: psi = _applyk(psi, PAULI[rng.integers(3)], [q], n)
            p = np.abs(psi) ** 2; p /= p.sum(); samples += list(rng.choice(len(p), size=base + (i < extra), p=p))
    for s in samples:
        bits = [(int(s) >> (n - 1 - i)) & 1 for i in range(n)]
        bits = [b ^ (rng.random() < readout) for b in bits]; k = "".join(map(str, map(int, bits))); counts[k] = counts.get(k, 0) + 1
    return dict(sorted(counts.items()))

def lower(c):
    """Decompose ccx/ccz into 1- and 2-qubit gates (standard 6-CNOT form). mcz with >3 qubits is left as is."""
    out = []
    for g in c["gates"]:
        n_, q = g["g"], g["q"]
        if n_ in ("ccx", "ccz") or (n_ == "mcz" and len(q) <= 3):
            if n_ == "mcz" and len(q) == 2: out.append({"g": "cz", "q": q}); continue
            a, b, t = q
            seq = [("h", [t])] if n_ != "ccx" else []
            seq = [("h", [t])] + [("cx", [b, t]), ("tdg", [t]), ("cx", [a, t]), ("t", [t]), ("cx", [b, t]), ("tdg", [t]), ("cx", [a, t]),
                                  ("t", [b]), ("t", [t]), ("h", [t]), ("cx", [a, b]), ("t", [a]), ("tdg", [b]), ("cx", [a, b])]
            if n_ != "ccx": seq = [("h", [t])] + seq  # ccz = H_t ccx H_t
            out += [{"g": x, "q": y} for x, y in seq]
            if n_ != "ccx": out.append({"g": "h", "q": [t]})
        else: out.append(g)
    return {"n": c["n"], "gates": out}

def depth(c):
    lv = [0] * c["n"]
    for g in c["gates"]: m = max(lv[q] for q in g["q"]) + 1; [lv.__setitem__(q, m) for q in g["q"]]
    return max(lv) if lv else 0

def stats(c):
    cx = sum(g["g"] in ("cx", "cz", "cp") for g in c["gates"]) + 3 * sum(g["g"] == "swap" for g in c["gates"]) + 6 * sum(g["g"] in ("ccx", "ccz") or (g["g"] == "mcz" and len(g["q"]) == 3) for g in c["gates"]) + sum(g["g"] == "mcz" and len(g["q"]) == 2 for g in c["gates"]) + sum(8 * (len(g["q"]) - 2) for g in c["gates"] if g["g"] == "mcz" and len(g["q"]) > 3)
    return dict(gates=len(c["gates"]), depth=depth(c), cnot_count=cx, swaps=sum(g["g"] == "swap" for g in c["gates"]))

def transpile_linear(c):
    """Lower to 1q/2q gates, route 2q gates onto a line with SWAPs, then restore logical order."""
    c = lower(c); n = c["n"]; pos = list(range(n)); out = []
    for g in c["gates"]:
        if len(g["q"]) == 1: out.append({**g, "q": [pos[g["q"][0]]]}); continue
        if len(g["q"]) > 2: raise ValueError("multi-controlled gate with >3 qubits cannot be routed")
        a, b = g["q"]
        while abs(pos[a] - pos[b]) > 1:
            pa, pb = pos[a], pos[b]; nxt = pa + (1 if pb > pa else -1); other = pos.index(nxt)
            out.append({"g": "swap", "q": [pa, nxt], "routing": True}); pos[a], pos[other] = nxt, pa
        out.append({**g, "q": [pos[a], pos[b]]})
    for l in range(n):
        while pos[l] != l:
            p = pos[l]; nxt = p + (-1 if p > l else 1); other = pos.index(nxt)
            out.append({"g": "swap", "q": [p, nxt], "routing": True}); pos[l], pos[other] = nxt, p
    return {"n": n, "gates": out}

def ghz(n): return {"n": n, "gates": [{"g": "h", "q": [0]}] + [{"g": "cx", "q": [i - 1, i]} for i in range(1, n)]}
def fidelity_same(c1, c2): return float(abs(np.vdot(statevector(c1), statevector(c2))) ** 2)

# ---- observables ----
def pauli_expect(psi, s, n):
    """<psi| P |psi> for a Pauli string like 'ZZI' (qubit 0 is leftmost)."""
    phi = psi
    for q, ch in enumerate(s):
        if ch != "I": phi = _applyk(phi, {"X": G1["x"], "Y": G1["y"], "Z": G1["z"]}[ch], [q], n)
    return float(np.vdot(psi, phi).real)
def energy(psi, H, n): return sum(cf * pauli_expect(psi, s, n) for cf, s in H)
def ham_matrix(H, n):
    P = {"I": I2, "X": G1["x"], "Y": G1["y"], "Z": G1["z"]}; M = np.zeros((2 ** n, 2 ** n), dtype=complex)
    for cf, s in H:
        m = np.array([[1]], dtype=complex)
        for ch in s: m = np.kron(m, P[ch])
        M += cf * m
    return M
