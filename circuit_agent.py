"""Track-08 loop: Plan -> Generate circuit -> Simulate -> Analyze noise/depth -> Refine (fix errors, match linear coupling map, cut CNOTs)."""
from __future__ import annotations
import json, re, copy
import sim, algorithms as A
from agent import _json

PLAN_SYS = """You are the PLANNER of a quantum circuit agent. Return JSON only:
{"goal":"one sentence","n_qubits":int(1-6),"hardware":"all-to-all|linear","algorithm":"short name, e.g. ghz|bell|grover|qft|other","expected":{"outcomes":["bitstrings that should hold ~all probability, e.g. 000,111"],"note":"why"}}
'linear' if the user mentions linear/nearest-neighbour connectivity."""
GEN_SYS = """You are the CIRCUIT GENERATOR. Return JSON only: {"n":int,"gates":[{"g":"h","q":[0]},{"g":"cx","q":[0,1]},{"g":"ry","q":[1],"theta":0.5}]}
Allowed g: h x y z s sdg t tdg id rx ry rz (1 qubit; rx/ry/rz need theta in radians), cx cz swap cp (2 qubits; cp needs theta), ccx ccz (3 qubits), mcz (>=2 qubits, all-controlled Z). Qubit 0 is the leftmost bit of outcomes. No measurements."""
REFINE_SYS = GEN_SYS + "\nYou are REFINING an existing circuit. Keep the SAME output state but fix the listed problems. Return the full new circuit."

def _fallback(text, n_hint=None):
    t = text.lower(); m = re.search(r"(\d+)\s*-?\s*qubit", t); n = int(m.group(1)) if m else (n_hint or 2)
    n = max(1, min(6, n))
    if "bell" in t: return sim.ghz(2)
    return sim.ghz(max(2, n))

def chainify(c):
    """cx(0,i) fan-out -> nearest-neighbour chain cx(i-1,i). Equivalent for GHZ-like circuits; caller verifies by fidelity."""
    out = copy.deepcopy(c)
    for g in out["gates"]:
        if g["g"] == "cx" and g["q"][0] == 0 and g["q"][1] > 1: g["q"] = [g["q"][1] - 1, g["q"][1]]
    return out

def analyze(c, expected, hw):
    ideal = sim.statevector(c); p = abs(ideal) ** 2; n = c["n"]
    probs = {format(i, f"0{n}b"): float(x) for i, x in enumerate(p) if x > 1e-9}
    exp = [o for o in (expected or {}).get("outcomes", []) if isinstance(o, str) and len(o) == n]
    mass = sum(probs.get(o, 0) for o in exp) if exp else None
    noisy = sim.run_shots(c, 1024, noise=0.01, seed=7)
    noisy_mass = sum(noisy.get(o, 0) for o in exp) / 1024 if exp else None
    st = sim.stats(c)
    try: tr = sim.transpile_linear(c) if hw == "linear" else c
    except ValueError: tr = c
    return dict(probs=probs, expected_mass=mass, noisy_expected_mass=noisy_mass, stats=st, transpiled=tr, transpiled_stats=sim.stats(tr),
                fidelity_after_transpile=sim.fidelity_same(c, tr), noisy_counts=noisy)

def run_circuit_agent(prompt, router, emit, max_iters=3):
    p, raw = router.call("planner", PLAN_SYS, f"REQUEST: {prompt}", max_tokens=500, temperature=0)
    plan = _json(raw, {}); n = plan.get("n_qubits") if isinstance(plan.get("n_qubits"), int) else None
    hw = "linear" if (plan.get("hardware") == "linear" or "linear" in prompt.lower() or "nearest" in prompt.lower()) else "all-to-all"
    expected = plan.get("expected") if isinstance(plan.get("expected"), dict) else {}
    alg = (str(plan.get("algorithm", "")) + " " + prompt).lower(); nn = n or 3
    if "ghz" in alg: expected = {"outcomes": ["0" * nn, "1" * nn], "note": "GHZ: equal superposition of all-0 and all-1 (rule-based)"}
    elif "bell" in alg: n = 2; expected = {"outcomes": ["00", "11"], "note": "Bell state (rule-based)"}
    tm = None
    if "grover" in alg:
        mk = re.search(r"(?<![0-9])[01]{2,6}(?![0-9])", prompt); marked = mk.group(0) if mk else None; nq = len(marked) if marked else (n or 3); marked = marked or "1" * nq
        tm = (A.grover(nq, marked), {"outcomes": [marked], "min_mass": 0.9, "note": f"Grover: marked state {marked} (rule-based)"}, nq)
    elif "qft" in alg or "fourier" in alg: nq = n or 3; tm = (A.qft(nq), {}, nq)
    if tm: expected = tm[1]; n = tm[2]
    emit(agent="planner", step="plan", model=str(p), goal=plan.get("goal", prompt), n_qubits=n, hardware=hw, algorithm=plan.get("algorithm"), expected=expected)
    if tm: c, src = tm[0], "verified template builder"
    elif "ghz" in alg or "bell" in alg: c, src = (sim.ghz(2) if "bell" in alg else sim.ghz(n or 3)), "verified template builder"
    else:
        p, raw = router.call("structured", GEN_SYS, f"REQUEST: {prompt}\nPLAN: {json.dumps(plan)}", max_tokens=900, temperature=0.1, fast=True)
        c = _json(raw, {}); src = str(p)
        if sim.validate(c): c = _fallback(prompt, n); src = "fallback template"
    emit(agent="generator", step="circuit", model=src, circuit=c)
    best = None; best_score = None; first = None
    def score(a, hw):
        em = a["expected_mass"] if a["expected_mass"] is not None else 1.0
        sw = a["transpiled_stats"]["swaps"] if hw == "linear" else 0
        return (round(em, 3), -sw, -a["stats"]["cnot_count"])
    for it in range(max_iters):
        errs = sim.validate(c)
        if errs: emit(agent="analyzer", step="invalid", iteration=it, errors=errs); c = _fallback(prompt, n); continue
        a = analyze(c, expected, hw)
        emit(agent="simulator", step="simulate", iteration=it, circuit=c, probs=a["probs"], noisy_counts=a["noisy_counts"],
             bloch=sim.bloch(sim.statevector(c), c["n"]), stats=a["stats"])
        problems = []
        if a["expected_mass"] is not None and a["expected_mass"] < expected.get("min_mass", 0.95): problems.append(f"ideal probability on expected outcomes is only {a['expected_mass']:.2f}; expected {expected.get('outcomes')}")
        if hw == "linear" and a["transpiled_stats"]["swaps"]: problems.append(f"needs {a['transpiled_stats']['swaps']} routing SWAPs on a linear map (CNOTs {a['stats']['cnot_count']} -> {a['transpiled_stats']['cnot_count']}); rewrite using only nearest-neighbour two-qubit gates")
        emit(agent="analyzer", step="analyze", iteration=it, expected_mass=a["expected_mass"], noisy_expected_mass=a["noisy_expected_mass"],
             stats=a["stats"], transpiled_stats=a["transpiled_stats"], problems=problems)
        if first is None: first = (c, a)
        sc = score(a, hw)
        if best is None or sc > best_score: best, best_score = (c, a), sc
        elif it > 0: emit(agent="refiner", step="rejected", iteration=it, reason="refinement scored worse; keeping best so far")
        if not problems: break
        # REFINE: LLM first, deterministic rewrite as fallback; accept only if the state is preserved (or the expected outcomes now hold)
        cand, who = None, None
        if src.startswith("verified template") and not (hw == "linear" and a["transpiled_stats"]["swaps"]): break
        p, raw = router.call("structured", REFINE_SYS, f"REQUEST: {prompt}\nCIRCUIT: {json.dumps(c)}\nPROBLEMS:\n- " + "\n- ".join(problems), max_tokens=900, temperature=0.1, fast=True)
        j = _json(raw, {})
        if not sim.validate(j): cand, who = j, str(p)
        if cand is None or (hw == "linear" and sim.transpile_linear(cand) and sim.stats(sim.transpile_linear(cand))["swaps"]):
            ch = chainify(c)
            if sim.fidelity_same(c, ch) > 0.999: cand, who = ch, "rule: fan-out→chain"
        if cand is not None and not sim.validate(cand) and cand["n"] == c["n"] and expected.get("outcomes"):
            ca = analyze(cand, expected, hw)
            if score(ca, hw) <= sc: cand = None  # reject: not an improvement
        if cand is None: break
        emit(agent="refiner", step="refine", iteration=it, model=who, circuit=cand,
             state_fidelity_vs_previous=round(sim.fidelity_same(c, cand), 4) if cand["n"] == c["n"] else None)
        c = cand
    c, a = best
    emit(agent="orchestrator", step="final", circuit=c, probs=a["probs"], noisy_counts=a["noisy_counts"], bloch=sim.bloch(sim.statevector(c), c["n"]),
         stats=a["stats"], transpiled=a["transpiled"], transpiled_stats=a["transpiled_stats"], hardware=hw,
         expected_mass=a["expected_mass"], noisy_expected_mass=a["noisy_expected_mass"], qasm=to_qasm(c),
         before_circuit=first[0] if first else c, before_stats=(first[1]["transpiled_stats"] if hw == "linear" else first[1]["stats"]) if first else a["stats"],
         after_stats=a["transpiled_stats"] if hw == "linear" else a["stats"], before_transpiled=first[1]["transpiled"] if first else None)

def to_qasm(c):
    L = ["OPENQASM 2.0;", 'include "qelib1.inc";', f"qreg q[{c['n']}];", f"creg c[{c['n']}];"]
    for g in c["gates"]:
        q = ",".join(f"q[{x}]" for x in g["q"]); name = g["g"]
        L.append(f"{name}({g['theta']}) {q};" if "theta" in g else f"{name} {q};")
    return "\n".join(L + [f"measure q -> c;"])
