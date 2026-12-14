"""Equivalence-checked circuit optimizer that records every rewrite, so the UI can animate CNOT reduction.
Rules: cancel adjacent self-inverse pairs, merge adjacent rotations, fuse s/t chains, cz/cx commutation (rz,z,s,t,sdg,tdg through a cx
control; x,rx through a cx target), swap = 3 cx accounting. Every result is verified against the original by statevector fidelity."""
import math, copy
import sim
SELF = {"h", "x", "y", "z", "cx", "cz", "swap", "ccx", "ccz"}
PHASE = {"z": math.pi, "s": math.pi / 2, "sdg": -math.pi / 2, "t": math.pi / 4, "tdg": -math.pi / 4, "rz": None}
THROUGH_CTRL = {"z", "s", "sdg", "t", "tdg", "rz"}; THROUGH_TGT = {"x", "rx"}

def cx_count(c): return sum(1 for g in sim.lower(c)["gates"] if g["g"] in ("cx", "cz")) if True else 0
def _ph(g): return g.get("theta", 0.0) if g["g"] == "rz" else PHASE[g["g"]]

def _reach(gates, i):
    """per qubit of gate i: indices of later gates reachable by passing only commuting gates (last one is the first blocker)."""
    out = []
    for q in gates[i]["q"]:
        r = []
        for j in range(i + 1, len(gates)):
            h = gates[j]
            if q in h["q"]:
                r.append(j)
                if not _commutes(gates[i], h, q): break
        out.append(set(r))
    return out

def _commutes(a, b, q):
    for x, y in ((a, b), (b, a)):
        if x["g"] == "cx" and y["g"] in THROUGH_CTRL and y["q"][0] == x["q"][0] == q: return True
        if x["g"] == "cx" and y["g"] in THROUGH_TGT and y["q"][0] == x["q"][1] == q: return True
        if x["g"] == "cz" and y["g"] in THROUGH_CTRL and q in x["q"]: return True
    if a["g"] == "cz" and b["g"] == "cz": return True
    if a["g"] == "cx" and b["g"] == "cx" and a["q"][0] == b["q"][0] == q: return True
    if a["g"] == "cx" and b["g"] == "cx" and a["q"][1] == b["q"][1] == q: return True
    return False

def _pair_cancel(gates):
    for i, a in enumerate(gates):
        cand = set.intersection(*_reach(gates, i)) if gates[i]["q"] else set()
        for j in sorted(cand):
          b = gates[j]
          if set(b["q"]) != set(a["q"]): continue
          sym = a["g"] in ("cz", "swap")
          same_q = a["q"] == b["q"] or (sym and sorted(a["q"]) == sorted(b["q"]))
          if a["g"] == b["g"] and a["g"] in SELF and same_q: return i, j, None, f"{a['g']} {a['q']} cancels with its inverse"
          if {a["g"], b["g"]} == {"s", "sdg"} or {a["g"], b["g"]} == {"t", "tdg"}:
              if a["q"] == b["q"]: return i, j, None, f"{a['g']} and {b['g']} cancel on q{a['q'][0]}"
          if a["g"] in PHASE and b["g"] in PHASE and a["q"] == b["q"]:
              tot = (_ph(a) + _ph(b)) % (2 * math.pi)
              if abs(tot) < 1e-9 or abs(tot - 2 * math.pi) < 1e-9: return i, j, None, f"phase gates on q{a['q'][0]} sum to identity"
              return i, j, {"g": "rz", "q": a["q"], "theta": tot}, f"merge phase gates on q{a['q'][0]} into one rz"
          if a["g"] in ("rx", "ry", "rz") and b["g"] == a["g"] and a["q"] == b["q"]:
              tot = (a["theta"] + b["theta"]) % (4 * math.pi)
              if abs(tot) < 1e-9: return i, j, None, f"{a['g']} rotations cancel"
              return i, j, {"g": a["g"], "q": a["q"], "theta": tot}, f"merge two {a['g']} rotations"
    return None

def optimize(c):
    """Returns {optimized, frames, before, after, equivalent, fidelity}. Works on the lowered circuit (ccx/ccz -> cx+1q)."""
    cur = copy.deepcopy(sim.lower(c)); orig = copy.deepcopy(cur)
    frames = [dict(circuit=copy.deepcopy(cur), note="Original circuit", removed=[], cx=_cx(cur), depth=sim.depth(cur))]
    for _ in range(400):
        r = _pair_cancel(cur["gates"])
        if not r: break
        i, j, new, note = r; gs = cur["gates"]
        removed = [i, j] if new is None else [i, j]
        before_idx = (i, j)
        if new is None: gs = [g for k, g in enumerate(gs) if k not in (i, j)]
        else: gs = [g for k, g in enumerate(gs) if k not in (i, j)]; gs.insert(i, new)
        cur = dict(cur, gates=gs)
        frames[-1]["removed"] = list(before_idx)   # highlight on the PREVIOUS frame what disappears next
        frames.append(dict(circuit=copy.deepcopy(cur), note=note, removed=[], cx=_cx(cur), depth=sim.depth(cur)))
    import random; rnd = random.Random(7); f = 1.0
    for _ in range(4):   # equivalence on random product input states, not just |0>
        pre = [{"g": r, "q": [q], "theta": rnd.uniform(0, 6.28)} for q in range(orig["n"]) for r in ("ry", "rz")]
        f = min(f, sim.fidelity_same(dict(orig, gates=pre + orig["gates"]), dict(cur, gates=pre + cur["gates"])))
    return dict(optimized=cur, frames=frames, before=dict(cx=_cx(orig), gates=len(orig["gates"]), depth=sim.depth(orig)),
                after=dict(cx=_cx(cur), gates=len(cur["gates"]), depth=sim.depth(cur)), equivalent=f > 1 - 1e-8, fidelity=round(f, 10))

def _cx(c): return sum(1 for g in c["gates"] if g["g"] in ("cx", "cz")) + 3 * sum(1 for g in c["gates"] if g["g"] == "swap")

def demo_circuits():
    """Circuits where a naive transpile/decomposition leaves removable CNOTs."""
    import algorithms
    d = {}
    g = algorithms.build("grover", n=3, marked="101")["circuit"] if isinstance(algorithms.build("grover", n=3, marked="101"), dict) and "circuit" in algorithms.build("grover", n=3, marked="101") else algorithms.build("grover", n=3, marked="101")
    d["grover3_decomposed"] = g
    t = sim.transpile_linear(sim.ghz(5)); d["ghz5_transpiled"] = t if "gates" in t else t.get("circuit", t)
    d["redundant_entangler"] = {"n": 3, "gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [1, 2]}, {"g": "rz", "q": [0], "theta": 0.4}, {"g": "cx", "q": [0, 2]}, {"g": "rz", "q": [0], "theta": 0.3}, {"g": "cx", "q": [0, 2]}, {"g": "cx", "q": [1, 2]}, {"g": "h", "q": [2]}, {"g": "h", "q": [2]}]}
    return d
