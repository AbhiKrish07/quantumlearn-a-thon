"""Track-08 loop: Plan -> Generate circuit -> Simulate -> Analyze noise/depth -> Refine (fix errors, match linear coupling map, cut CNOTs)."""
from __future__ import annotations
import json, re, copy, math
import sim, algorithms as A
from run_schema import new_run, event as run_event, apply_event, normalize_legacy_event

PLAN_SYS = """You are the PLANNER of a quantum circuit agent. Return JSON only:
{"goal":"one sentence","n_qubits":int(1-6),"hardware":"all-to-all|linear","algorithm":"short name, e.g. ghz|bell|grover|qft|other","expected":{"outcomes":["bitstrings that should hold ~all probability, e.g. 000,111"],"note":"why"}}
'linear' if the user mentions linear/nearest-neighbour connectivity."""
GEN_SYS = """You are the CIRCUIT GENERATOR. Return JSON only: {"n":int,"gates":[{"g":"h","q":[0]},{"g":"cx","q":[0,1]},{"g":"ry","q":[1],"theta":0.5}]}
Allowed g: h x y z s sdg t tdg id rx ry rz (1 qubit; rx/ry/rz need theta in radians), cx cz swap cp (2 qubits; cp needs theta), ccx ccz (3 qubits), mcz (>=2 qubits, all-controlled Z). Qubit 0 is the leftmost bit of outcomes. No measurements."""
REFINE_SYS = GEN_SYS + "\nYou are REFINING an existing circuit. Keep the SAME output state but fix the listed problems. Return the full new circuit."

MAX_OBJECTIVE_QUBITS = 6

def _circuit_errors(c):
    """Validate untrusted structured output before any simulator allocation."""
    if not isinstance(c, dict): return ["circuit must be an object"]
    if type(c.get("n")) is not int or not 1 <= c["n"] <= MAX_OBJECTIVE_QUBITS:
        return ["n must be an integer in 1..6"]
    if not isinstance(c.get("gates"), list): return ["gates must be a list"]
    for g in c["gates"]:
        if not isinstance(g, dict) or not isinstance(g.get("g"), str) or not isinstance(g.get("q"), list):
            return ["malformed gate"]
        if any(type(q) is not int for q in g["q"]): return ["invalid qubit index"]
        if "theta" in g:
            try: finite = type(g["theta"]) in (int, float) and math.isfinite(g["theta"])
            except OverflowError: finite = False
            if not finite: return ["theta must be finite"]
    return sim.validate(c)

def _objective(expected, n):
    if not isinstance(expected, dict): return [], None, False
    raw = expected.get("outcomes", [])
    if not isinstance(raw, list): return [], None, False
    valid = all(isinstance(x, str) and len(x) == n and set(x) <= {"0", "1"} for x in raw)
    outcomes = list(dict.fromkeys(x for x in raw if isinstance(x, str) and len(x) == n and set(x) <= {"0", "1"}))
    threshold = expected.get("min_mass", .95)
    valid_threshold = type(threshold) in (int, float) and 0 <= threshold <= 1 and math.isfinite(threshold)
    if "state" in expected and expected["state"] not in ("bell", "ghz"): valid = False
    if "n_qubits" in expected and (type(expected["n_qubits"]) is not int or expected["n_qubits"] != n): valid = False
    return outcomes, threshold if valid_threshold else None, valid and valid_threshold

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

def verify_objective(c, expected, hardware="all-to-all"):
    """Check objectives; the all-zero/all-one pair denotes canonical GHZ+.

    Fidelity is ideal-state fidelity (global phase invariant), not a noisy
    state certification. Other outcome sets retain probability-only semantics.
    """
    checks, problems = [], []
    if hardware not in ("all-to-all", "linear"):
        checks.append({"id": "hardware_connectivity", "label": "Supported hardware", "ok": False})
        problems.append("unsupported hardware connectivity")
    errs = _circuit_errors(c)
    checks.append({"id": "circuit_valid", "label": "Circuit is valid", "ok": not bool(errs), "details": errs})
    if errs: return checks, ["invalid circuit: " + "; ".join(errs)]
    ideal = sim.statevector(c); probs = abs(ideal) ** 2; n = c["n"]
    outcomes, threshold, target_valid = _objective(expected, n)
    mass = sum(float(probs[int(x, 2)]) for x in outcomes) if outcomes else None
    target_ok = target_valid and (mass is None or mass + 1e-12 >= threshold)
    checks.append({"id": "target_probability", "label": "Expected outcomes have sufficient probability", "ok": target_ok,
                   "value": mass, "threshold": threshold, "outcomes": outcomes})
    if not target_valid:
        problems.append("objective specification contains invalid outcomes or probability threshold")
    elif not target_ok:
        problems.append(f"objective probability {mass:.3f} is below required {threshold:.3f} for {outcomes}")
    # Legacy canonical objectives use the all-zero/all-one pair. Explicit
    # state metadata also enforces the requested dimension, independent of mass.
    state = expected.get("state") if isinstance(expected, dict) else None
    canonical = state in ("bell", "ghz") or (n >= 2 and set(outcomes) == {"0" * n, "1" * n})
    if canonical:
        fidelity = float(abs((ideal[0] + ideal[-1]) / math.sqrt(2)) ** 2)
        dimension_ok = n >= 2 and (state != "bell" or n == 2)
        if isinstance(expected, dict) and "n_qubits" in expected:
            dimension_ok = dimension_ok and type(expected["n_qubits"]) is int and expected["n_qubits"] == n
        ok = dimension_ok and fidelity >= 1 - 1e-9
        checks.append({"id": "target_state_fidelity", "label": "Canonical Bell/GHZ state fidelity", "ok": ok,
                       "value": fidelity, "threshold": 1 - 1e-9})
        if not ok: problems.append("canonical Bell/GHZ state fidelity or qubit count does not match objective")
    elif state is not None:
        checks.append({"id": "target_state_fidelity", "ok": False, "label": "Unsupported target state"})
        problems.append("unsupported target state specification")
    try:
        routed = sim.transpile_linear(c) if hardware == "linear" else c
        swaps = sim.stats(routed).get("swaps", 0)
        checks.append({"id": "hardware_connectivity", "label": "Circuit fits hardware connectivity", "ok": not (hardware == "linear" and swaps), "swaps": swaps})
        if hardware == "linear" and swaps:
            problems.append(f"linear hardware requires {swaps} routing SWAPs")
    except ValueError as exc:
        checks.append({"id": "hardware_connectivity", "label": "Circuit fits hardware connectivity", "ok": False, "error": str(exc)})
        problems.append("cannot map circuit to linear hardware")
    return checks, problems

def repair_for_objective(prompt, c, expected, hardware):
    """Deterministic repair for the supported showcase objectives."""
    if _circuit_errors(c): return None, None
    outcomes, _, valid = _objective(expected, c["n"])
    if not valid: return None, None
    text = prompt.lower()
    if "grover" in text:
        marked = next(iter(outcomes), None)
        if marked and c["n"] >= 2: return A.grover(c["n"], marked), "verified Grover template"
    if "bell" in text: return sim.ghz(2), "verified Bell template"
    if "ghz" in text:
        fixed = sim.ghz(c.get("n", 3))
        return fixed, "verified GHZ template"
    if hardware == "linear":
        candidate = chainify(c)
        if not sim.validate(candidate) and sim.fidelity_same(c, candidate) > 0.999:
            return candidate, "rule: fan-out to nearest-neighbour chain"
    return None, None

def analyze(c, expected, hw):
    errors = _circuit_errors(c)
    if errors: raise ValueError("; ".join(errors))
    ideal = sim.statevector(c); p = abs(ideal) ** 2; n = c["n"]
    probs = {format(i, f"0{n}b"): float(x) for i, x in enumerate(p) if x > 1e-9}
    exp, _, _ = _objective(expected, n)
    mass = sum(probs.get(o, 0) for o in exp) if exp else None
    noisy = sim.run_shots(c, 1024, noise=0.01, seed=7)
    noisy_mass = sum(noisy.get(o, 0) for o in exp) / 1024 if exp else None
    st = sim.stats(c)
    try: tr = sim.transpile_linear(c) if hw == "linear" else c
    except ValueError: tr = c
    checks, problems = verify_objective(c, expected, hw)
    return dict(probs=probs, expected_mass=mass, noisy_expected_mass=noisy_mass, stats=st, transpiled=tr, transpiled_stats=sim.stats(tr),
                fidelity_after_transpile=sim.fidelity_same(c, tr), noisy_counts=noisy, checks=checks, problems=problems)

def run_circuit_agent(prompt, router, emit, max_iters=3):
    run = new_run(prompt, "circuit")
    original_emit = emit
    def emit(**payload):
        raw = dict(payload)
        normalized = normalize_legacy_event({k: v for k, v in raw.items() if k != "run"})
        if raw.get("step") == "final":
            normalized["event"] = "run_completed" if raw["workflow"]["verification"]["passed"] else "run_failed"
            if normalized["event"] == "run_failed": normalized["error"] = "; ".join(raw.get("problems", []))
        apply_event(run, normalized)
        raw["event"] = normalized["event"]
        if "run" in raw: raw["run"] = copy.deepcopy(run)
        original_emit(**raw)
    run["events"].append(run_event("run_started", "plan", prompt=prompt))
    try: p, plan = router.call_json("planner", PLAN_SYS, f"REQUEST: {prompt}", max_tokens=500, temperature=0)
    except Exception: p, plan = "fallback planner", {}
    def reject(message):
        emit(agent="orchestrator", step="error", phase="plan", error=message, run=run)
    if type(max_iters) is not int or max_iters < 1:
        reject("max_iters must be a positive integer"); return
    if not isinstance(plan, dict):
        reject("structured plan must be an object"); return
    n = plan.get("n_qubits")
    requested = re.search(r"(\d+)\s*-?\s*qubit", prompt.lower())
    requested_n = int(requested.group(1)) if requested and len(requested.group(1)) < 10 else (MAX_OBJECTIVE_QUBITS + 1 if requested else None)
    if ("n_qubits" in plan and (type(n) is not int or not 1 <= n <= MAX_OBJECTIVE_QUBITS)) or (requested_n is not None and not 1 <= requested_n <= MAX_OBJECTIVE_QUBITS):
        reject("requested qubit count must be an integer in 1..6"); return
    n = requested_n if requested_n is not None else n
    if any(key in plan and not isinstance(plan[key], str) for key in ("algorithm", "goal", "hardware")) or plan.get("hardware", "all-to-all") not in ("all-to-all", "linear"):
        reject("malformed structured plan fields"); return
    alg = (plan.get("algorithm", "") + " " + prompt).lower()
    if ("bell" in alg and n is not None and n != 2) or ("ghz" in alg and n == 1):
        reject("canonical Bell requires two qubits; GHZ requires at least two"); return
    if "expected" in plan and not _objective(plan["expected"], n or (2 if "bell" in alg else 3))[2]:
        reject("malformed objective specification in structured plan"); return
    hw = "linear" if (plan.get("hardware") == "linear" or "linear" in prompt.lower() or "nearest" in prompt.lower()) else "all-to-all"
    expected = plan.get("expected") if isinstance(plan.get("expected"), dict) else {}
    alg = (str(plan.get("algorithm", "")) + " " + prompt).lower(); nn = n or 3
    if "ghz" in alg: expected = {"state": "ghz", "n_qubits": nn, "outcomes": ["0" * nn, "1" * nn], "note": "GHZ: equal superposition of all-0 and all-1 (rule-based)"}
    elif "bell" in alg: n = 2; expected = {"state": "bell", "n_qubits": 2, "outcomes": ["00", "11"], "note": "Bell state (rule-based)"}
    tm = None
    if "grover" in alg:
        mk = re.search(r"(?<![0-9])[01]{2,6}(?![0-9])", prompt); marked = mk.group(0) if mk else None; nq = len(marked) if marked else (n or 3); marked = marked or "1" * nq
        if nq < 2:
            reject("Grover requires at least two qubits"); return
        tm = (A.grover(nq, marked), {"outcomes": [marked], "min_mass": 0.9, "note": f"Grover: marked state {marked} (rule-based)"}, nq)
    elif "qft" in alg or "fourier" in alg: nq = n or 3; tm = (A.qft(nq), {}, nq)
    if tm: expected = tm[1]; n = tm[2]
    emit(agent="planner", step="plan", model=str(p), goal=plan.get("goal", prompt), n_qubits=n, hardware=hw, algorithm=plan.get("algorithm"), expected=expected)
    if tm: c, src = tm[0], "verified template builder"
    elif "ghz" in alg and hw == "linear" and (n or 3) >= 3:
        # Start from the direct fan-out construction as the agent's explicit
        # logical draft. It prepares GHZ, but its non-neighbour CX gates require
        # routing on a line; the verifier/refiner then demonstrates that repair.
        count = n or 3
        c = {"n": count, "gates": [{"g": "h", "q": [0]}] + [{"g": "cx", "q": [0, q]} for q in range(1, count)]}
        src = "verified template GHZ fan-out draft"
    elif "ghz" in alg or "bell" in alg: c, src = (sim.ghz(2) if "bell" in alg else sim.ghz(n or 3)), "verified template builder"
    else:
        try: p, generated = router.call_json("structured", GEN_SYS, f"REQUEST: {prompt}\nPLAN: {json.dumps(plan)}", max_tokens=900, temperature=0.1, fast=True)
        except Exception: p, generated = "structured fallback", {}
        c = generated; src = str(p)
        if _circuit_errors(c):
            reject("malformed generated circuit: " + "; ".join(_circuit_errors(c))); return
        if n is not None and c["n"] != n:
            reject("generated circuit qubit count does not match plan"); return
    emit(agent="generator", step="circuit", model=src, circuit=c)
    best = None; best_score = None; first = None
    def score(a, hw):
        em = a["expected_mass"] if a["expected_mass"] is not None else 1.0
        sw = a["transpiled_stats"]["swaps"] if hw == "linear" else 0
        fidelity = next((check["value"] for check in a["checks"] if check["id"] == "target_state_fidelity" and "value" in check), 1.0)
        return (not bool(a["problems"]), fidelity, round(em, 3), -sw, -a["stats"]["cnot_count"])
    for it in range(max_iters):
        errs = _circuit_errors(c)
        if errs: emit(agent="analyzer", step="invalid", iteration=it, errors=errs); c = _fallback(prompt, n); continue
        a = analyze(c, expected, hw)
        emit(agent="simulator", step="simulate", iteration=it, circuit=c, probs=a["probs"], noisy_counts=a["noisy_counts"],
             bloch=sim.bloch(sim.statevector(c), c["n"]), stats=a["stats"])
        problems = list(a.get("problems", []))
        emit(agent="analyzer", step="analyze", iteration=it, expected_mass=a["expected_mass"], noisy_expected_mass=a["noisy_expected_mass"],
             stats=a["stats"], transpiled_stats=a["transpiled_stats"], problems=problems, checks=a.get("checks", []))
        if first is None: first = (c, a)
        sc = score(a, hw)
        if best is None or sc > best_score: best, best_score = (c, a), sc
        elif it > 0: emit(agent="refiner", step="rejected", iteration=it, reason="refinement scored worse; keeping best so far")
        if not problems: break
        # REFINE: LLM first, deterministic rewrite as fallback; accept only if the state is preserved (or the expected outcomes now hold)
        cand, who = None, None
        if src.startswith("verified template") and not (hw == "linear" and a["transpiled_stats"]["swaps"]): break
        try: p, j = router.call_json("structured", REFINE_SYS, f"REQUEST: {prompt}\nCIRCUIT: {json.dumps(c)}\nPROBLEMS:\n- " + "\n- ".join(problems), max_tokens=900, temperature=0.1, fast=True)
        except Exception: p, j = "repair fallback", {}
        if not _circuit_errors(j) and j["n"] == c["n"]: cand, who = j, str(p)
        try:
            needs_routing = cand is not None and hw == "linear" and sim.stats(sim.transpile_linear(cand))["swaps"]
        except ValueError:
            needs_routing = True
        if cand is None or needs_routing:
            cand, who = repair_for_objective(prompt, c, expected, hw)
        if cand is not None and (_circuit_errors(cand) or cand["n"] != c["n"]): cand = None
        if cand is not None and not expected.get("outcomes") and not expected.get("state") and sim.fidelity_same(c, cand) < 1 - 1e-9:
            cand = None
        if cand is not None:
            ca = analyze(cand, expected, hw)
            if score(ca, hw) <= sc: cand = None  # reject: not an improvement
        if cand is None: break
        emit(agent="refiner", step="refine", iteration=it, model=who, circuit=cand,
             state_fidelity_vs_previous=round(sim.fidelity_same(c, cand), 4) if cand["n"] == c["n"] else None)
        c = cand
    c, a = best
    # Keep a small, stable product-level summary alongside the detailed trace.
    # The UI and report exporters can use this without having to infer state
    # from individual model events.
    before = first[1] if first else a
    workflow = {
        "status": "completed" if not a["problems"] else "failed",
        "phases": [
            {"id": "plan", "label": "Plan", "status": "completed"},
            {"id": "generate", "label": "Generate circuit", "status": "completed"},
            {"id": "validate", "label": "Validate", "status": "completed"},
            {"id": "simulate", "label": "Simulate", "status": "completed"},
            {"id": "analyze", "label": "Analyze", "status": "completed"},
            {"id": "refine", "label": "Refine", "status": "completed" if first and first[0] != c else "not_needed"},
        ],
        "verification": {
            "valid": not bool(sim.validate(c)),
            "passed": not bool(a.get("problems")),
            "checks": a.get("checks", []),
            "expected_probability": a["expected_mass"],
            "noisy_expected_probability": a["noisy_expected_mass"],
            "state_fidelity": round(sim.fidelity_same(before.get("transpiled", before.get("circuit", c)), c), 6) if isinstance(before, dict) else None,
        },
        "improvements": {
            # For hardware-aware runs, compare like-for-like transpiled costs;
            # the draft's logical gate count alone hides inserted routing SWAPs.
            "depth_before": before["transpiled_stats"]["depth"] if hw == "linear" else before["stats"]["depth"],
            "depth_after": a["transpiled_stats"]["depth"] if hw == "linear" else a["stats"]["depth"],
            "cnot_before": before["transpiled_stats"]["cnot_count"] if hw == "linear" else before["stats"]["cnot_count"],
            "cnot_after": a["transpiled_stats"]["cnot_count"] if hw == "linear" else a["stats"]["cnot_count"],
            "swaps_before": before["transpiled_stats"].get("swaps", 0) if hw == "linear" else 0,
            "swaps_after": a["transpiled_stats"].get("swaps", 0) if hw == "linear" else 0,
            "swaps": a["transpiled_stats"].get("swaps", 0) if hw == "linear" else 0,
        },
    }
    run["status"] = workflow["status"]
    run["current_phase"] = "analyze"
    run["completed_at"] = run["events"][-1].get("ts") if run["events"] else None
    run["circuit"] = c
    run["verification"] = workflow["verification"]
    run["metrics"] = workflow["improvements"]
    # Materialize the phase lifecycle in the persisted run as well as in the
    # UI-friendly workflow summary.
    for phase in ("plan", "generate", "validate", "simulate", "analyze"):
        apply_event(run, run_event("phase_completed", phase))
    if workflow["phases"][-1]["status"] == "completed":
        apply_event(run, run_event("phase_completed", "refine"))
    emit(agent="orchestrator", step="final", circuit=c, probs=a["probs"], noisy_counts=a["noisy_counts"], bloch=sim.bloch(sim.statevector(c), c["n"]),
         stats=a["stats"], transpiled=a["transpiled"], transpiled_stats=a["transpiled_stats"], hardware=hw,
         expected_mass=a["expected_mass"], noisy_expected_mass=a["noisy_expected_mass"], qasm=to_qasm(c),
         before_circuit=first[0] if first else c, before_circuit_stats=first[1]["stats"] if first else a["stats"],
         before_stats=(first[1]["transpiled_stats"] if hw == "linear" else first[1]["stats"]) if first else a["stats"],
         after_stats=a["transpiled_stats"] if hw == "linear" else a["stats"], before_transpiled=first[1]["transpiled"] if first else None,
         workflow=workflow, run=run, verified=workflow["verification"]["passed"], checks=a.get("checks", []), problems=a.get("problems", []))

def to_qasm(c):
    L = ["OPENQASM 2.0;", 'include "qelib1.inc";', f"qreg q[{c['n']}];", f"creg c[{c['n']}];"]
    for g in c["gates"]:
        q = ",".join(f"q[{x}]" for x in g["q"]); name = g["g"]
        L.append(f"{name}({g['theta']}) {q};" if "theta" in g else f"{name} {q};")
    return "\n".join(L + [f"measure q -> c;"])
