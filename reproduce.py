"""Research-to-Experiment: paper -> experiment spec (LLM) -> simulation (code) -> numeric verdict (code, NOT the LLM) -> honest report."""
from __future__ import annotations
import json, re, math
import experiments as E, tools
from agent import _json

EXTRACT_SYS = """You turn a paper's abstract into a runnable simulation spec. Return JSON only:
{"experiment":"<one catalog key or null>","params":{...only keys listed for that experiment...},
 "claim":{"type":"exponential_decay|optimal_iterations|converges|degrades|none","text":"the specific claim from the abstract you are testing"},
 "faithfulness":"exact|approximate|not_simulatable","assumptions":["what you had to assume"],"missing_details":["what the abstract does not specify"]}
Pick null / not_simulatable if no catalog experiment tests the paper's main claim. Do not stretch to fit. CATALOG:
"""

def _catalog_text(): return json.dumps({k: dict(what=v["desc"], params=v["params"], tests=v["tests"]) for k, v in E.CATALOG.items()}, indent=1)

def heuristic_spec(p):
    t = (p["title"] + " " + p["abstract"]).lower(); a, params, claim = [], {}, ("none", "")
    if "barren" in t or "vanishing gradient" in t:
        cost = "local" if re.search(r"local cost|shallow", t) and "global" not in t else "global"
        return dict(experiment="barren_plateau", params={"cost": cost}, claim=dict(type="exponential_decay", text="gradient variance vanishes exponentially with number of qubits" + ("" if cost == "global" else " (local cost: polynomial expected)")),
                    faithfulness="approximate", assumptions=["hardware-efficient RY/RZ+CZ ansatz instead of the paper's exact circuit class", "random uniform initialisation (not a unitary 2-design)"], missing_details=["exact ansatz", "depth scaling"])
    if "grover" in t or "unstructured search" in t:
        return dict(experiment="grover_curve", params={}, claim=dict(type="optimal_iterations", text="optimal iteration count is about (pi/4) sqrt(N)"), faithfulness="exact", assumptions=["single marked item"], missing_details=[])
    if "variational quantum eigensolver" in t or "vqe" in t:
        return dict(experiment="vqe", params={}, claim=dict(type="converges", text="VQE converges to the ground-state energy"), faithfulness="approximate", assumptions=["transverse-field Ising Hamiltonian as the test problem"], missing_details=["molecule/Hamiltonian from paper"])
    return dict(experiment=None, params={}, claim=dict(type="none", text=""), faithfulness="not_simulatable", assumptions=[], missing_details=["no catalog experiment matches this paper"])

def judge(kind, claim_type, res):
    """Deterministic verdicts from numbers. returns (verdict, evidence list)."""
    s = res["summary"]; ev = []
    if claim_type == "exponential_decay":
        sl, r2 = s["slope_log10_per_qubit"], s["r2"]; ev.append(f"log10-variance slope = {sl:.3f} per qubit (variance x{s['variance_ratio_per_qubit']:.2f} per added qubit), R^2 = {r2:.2f}")
        if sl < -0.15 and r2 > 0.8: return "reproduced", ev
        if sl < -0.15: return "partially reproduced", ev + ["decay present but poor exponential fit"]
        return "not reproduced", ev + ["variance decays too slowly to call exponential (consistent with polynomial scaling)"]
    if claim_type == "optimal_iterations":
        ok = s["peak_iteration"] == s["theory_optimal_iteration"] and s["peak_probability"] > 0.9
        ev.append(f"peak at iteration {s['peak_iteration']} (theory {s['theory_optimal_iteration']}), P = {s['peak_probability']:.3f}; {s['quantum_queries']} oracle calls vs ~{s['classical_queries']} classical")
        return ("reproduced" if ok else "not reproduced"), ev
    if claim_type == "converges":
        ev.append(f"final energy {s['final_energy']:.4f} vs exact {s['exact_ground']:.4f} (relative error {s['rel_error'] * 100:.1f}%)")
        return ("reproduced" if s["rel_error"] < 0.02 else "partially reproduced" if s["rel_error"] < 0.15 else "not reproduced"), ev
    if claim_type == "degrades":
        ev.append(f"success {s['ideal']:.2f} -> {s['at_max_noise']:.2f}"); return ("reproduced" if s["at_max_noise"] < s["ideal"] - 0.05 else "not reproduced"), ev
    return "inconclusive", ["no testable claim"]

def run_reproduce(target, router, emit):
    """target: arXiv id/url, or free text containing the abstract/claim."""
    paper = None
    if re.search(r"\d{4}\.\d{4,5}|arxiv\.org", target):
        m = re.search(r"\d{4}\.\d{4,5}", target); paper = tools.get_arxiv(m.group(0)) if m else None
    if not paper: paper = dict(source="text", id="user", title=target[:80], authors=[], year=0, abstract=target, url="", venue="", citations=None)
    emit(agent="reader", step="paper", title=paper["title"], url=paper["url"], year=paper["year"])
    spec = None
    try:
        p, raw = router.call("structured", EXTRACT_SYS + _catalog_text(), f"TITLE: {paper['title']}\nABSTRACT: {paper['abstract']}", max_tokens=700, temperature=0, fast=True)
        spec = _json(raw, None); model = str(p)
        if not spec or spec.get("experiment") not in E.RUN: spec = None
    except Exception: pass
    if spec is None: spec, model = heuristic_spec(paper), "rule-based fallback"
    spec.setdefault("params", {}); spec.setdefault("claim", {"type": "none", "text": ""})
    emit(agent="extractor", step="spec", model=model, spec=spec)
    if not spec.get("experiment") or spec.get("faithfulness") == "not_simulatable":
        emit(agent="orchestrator", step="final", verdict="not simulatable", paper=paper, spec=spec, result=None, evidence=[], report=_report(paper, spec, None, "not simulatable", []), verified=True, sources=[]); return
    res = E.run(spec["experiment"], spec["params"]); emit(agent="simulator", step="experiment", kind=res["kind"], params=res["params"], series=res["series"], summary=res["summary"], xlabel=res["xlabel"], ylabel=res["ylabel"])
    verdict, evidence = judge(res["kind"], spec["claim"].get("type", "none"), res); emit(agent="judge", step="verdict", verdict=verdict, evidence=evidence)
    emit(agent="orchestrator", step="final", verdict=verdict, paper=paper, spec=spec, result=res, evidence=evidence, report=_report(paper, spec, res, verdict, evidence), verified=True, sources=[])

def _report(paper, spec, res, verdict, evidence):
    L = [f"# Reproducibility report", f"**Paper:** {paper['title']} ({paper['year'] or 'n/a'})  {paper['url']}", f"**Verdict: {verdict.upper()}**", ""]
    L += [f"**Claim tested:** {spec['claim'].get('text') or 'none'}", f"**Experiment:** `{spec.get('experiment')}`  with parameters `{json.dumps(res['params']) if res else '{}'}`",
          f"**Faithfulness:** {spec.get('faithfulness')} -- this is {'an exact simulation of the described method' if spec.get('faithfulness') == 'exact' else 'an approximation, not the exact setup of the authors'}.", ""]
    if evidence: L += ["## Evidence (computed by the simulator)"] + [f"- {e}" for e in evidence] + [""]
    if spec.get("assumptions"): L += ["## Assumptions made"] + [f"- {a}" for a in spec["assumptions"]] + [""]
    if spec.get("missing_details"): L += ["## Missing from the abstract"] + [f"- {a}" for a in spec["missing_details"]] + [""]
    L += ["## Limits", "- The verdict is computed from simulation numbers, not by a language model.", "- Only the abstract was read, not the full text or code.", "- Noiseless/ideal-noise simulation of small systems (<= 6 qubits) cannot confirm behaviour on real hardware or at scale."]
    return "\n".join(L)
