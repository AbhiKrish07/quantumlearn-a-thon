"""Multi-step natural-language tasks: 'build a 4-qubit GHZ, optimize it, then compare noise levels' -> typed plan -> executed steps with shared state.
Step types: circuit, optimize, simulate, experiment, reproduce, research. A rule-based splitter is used when the planner output is unusable."""
import re, json
import sim, optimizer, experiments as E, store
from agent import _json
from circuit_agent import run_circuit_agent

PLAN_SYS = """Split the user's quantum-computing request into an ordered list of steps. Output ONLY JSON: {"steps":[{"type":"circuit|optimize|simulate|experiment|reproduce|research","text":"short instruction","noise":0.0}]}
circuit = build a circuit (include algorithm and qubit count in text). optimize = reduce CNOT count of the latest circuit. simulate = run the latest circuit with noise (set noise 0..0.1; a noise sweep is several simulate steps).
experiment = a catalog simulation (grover curve, barren plateau, vqe, noise sweep). reproduce = test a paper's claim by simulation. research = literature question needing sources. At most 6 steps."""

def split_rules(q):
    parts = [p.strip() for p in re.split(r"\b(?:and then|then|after that|,\s*then|;|\bnext\b)\b", q, flags=re.I) if p and p.strip(" ,.")]
    steps = []
    for p in parts:
        l = p.lower()
        t = "optimize" if re.search(r"optimi[sz]|reduce (the )?cnot|fewer cnot|simplif", l) else "simulate" if re.search(r"noise|noisy|simulate|run it|measure", l) else "reproduce" if "reproduc" in l else "experiment" if re.search(r"plateau|vqe|sweep|grover curve|curve", l) else "research" if re.search(r"paper|literature|cite|survey", l) else "circuit"
        steps.append(dict(type=t, text=p, noise=0.02 if t == "simulate" else 0.0))
    return steps[:6] or [dict(type="circuit", text=q, noise=0.0)]

def run_task(question, router, emit, owner="local"):
    try:
        p, raw = router.call("planner", PLAN_SYS, question, max_tokens=500, temperature=0)
        steps = [s for s in _json(raw, {}).get("steps", []) if isinstance(s, dict) and s.get("type") in ("circuit", "optimize", "simulate", "experiment", "reproduce", "research")][:6]
    except Exception: steps = []
    steps = steps or split_rules(question)
    emit(agent="task_planner", step="plan", steps=[dict(i=i + 1, type=s["type"], text=s.get("text", "")) for i, s in enumerate(steps)])
    state = dict(circuit=None); results = []
    for i, s in enumerate(steps, 1):
        t, text = s["type"], s.get("text") or question
        emit(agent="task", step="start", i=i, type=t, text=text)
        try:
            if t == "circuit":
                box = {}
                run_circuit_agent(text, router, lambda **e: box.update(e) if e.get("step") == "final" else None)
                state["circuit"] = box.get("circuit"); r = dict(circuit=box.get("circuit"), stats=box.get("stats"), probs=box.get("probs"), qasm=box.get("qasm"))
            elif t == "optimize":
                if not state["circuit"]: raise ValueError("no circuit yet to optimize")
                o = optimizer.optimize(state["circuit"]); state["circuit"] = o["optimized"]; r = dict(circuit=o["optimized"], before=o["before"], after=o["after"], equivalent=o["equivalent"], frames=o["frames"])
            elif t == "simulate":
                if not state["circuit"]: raise ValueError("no circuit yet to simulate")
                nz = float(s.get("noise") or 0.02); c = state["circuit"]
                r = dict(noise=nz, counts=sim.run_shots(c, 2000, nz, 0.01, seed=7), probs={format(k, f"0{c['n']}b"): float(abs(a) ** 2) for k, a in enumerate(sim.statevector(c)) if abs(a) > 1e-4}, seed=7)
            elif t == "experiment":
                from agent import EXP_SYS
                pp, raw = router.call("structured", EXP_SYS.replace("{catalog}", json.dumps({k: dict(what=v["desc"], params=v["params"]) for k, v in E.CATALOG.items()})), f"REQUEST: {text}", max_tokens=250, temperature=0, fast=True)
                sp = _json(raw, {}); r = E.run(sp["kind"], sp.get("params"))
            elif t == "reproduce":
                from reproduce import run_reproduce; box = {}
                run_reproduce(text, router, lambda **e: box.update(e) if e.get("step") in ("final", "verdict") else None); r = box
            else:
                from agent import orchestrate; import tools; box = {}
                orchestrate(text, router, lambda **e: box.update(e) if e.get("step") == "final" else None, tools.search_all, "fast", None); r = dict(answer=box.get("answer"), sources=box.get("sources"))
            rid = store.save(t if t != "circuit" else "circuit", f"Task step {i}: {text[:60]}", r, owner=owner)
            results.append(dict(i=i, type=t, ok=True, run_id=rid)); emit(agent="task", step="done", i=i, type=t, result=r, run_id=rid)
        except Exception as e:
            results.append(dict(i=i, type=t, ok=False)); emit(agent="task", step="failed", i=i, type=t, error=f"{type(e).__name__}: {str(e)[:140]}")
    emit(agent="orchestrator", step="final", task=True, summary=results, circuit=state["circuit"], answer=f"Completed {sum(r['ok'] for r in results)} of {len(results)} steps.")
