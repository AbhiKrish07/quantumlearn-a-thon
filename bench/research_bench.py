"""Research-pipeline smoke/regression benchmark. Scored by code, not by a model:
 recall     - fraction of canonical papers (arXiv ids) that appear among the retrieved sources
 coverage   - fraction of required concept groups present in the answer (each group = any-of synonyms)
 cite_valid - structural integrity only: every [n] resolves to a retrieved source and the verifier did not flag it
 grounded   - fraction of extracted notes whose supporting quote is found in the source text
 refusal    - false-premise questions must be corrected, not elaborated (must contain a correction marker)

This is NOT a semantic answer-correctness benchmark. Citation resolution does not
prove that a source supports the adjacent claim. Gold titles, concept groups and
refusal markers are hand-authored and need independent quantum-expert review.
python3 bench/research_bench.py [mode] [limit]   -> bench/research_bench.json"""
import sys, os, json, time, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent, llm
CASES = [
 dict(q="Why do barren plateaus occur in variational quantum circuits and how does the cost function affect them?", gold=["barren plateaus in quantum neural network", "cost function dependent barren plateaus|cost function locality"], groups=[["barren plateau"], ["variance", "exponential"], ["global", "local"]]),
 dict(q="How does Grover's algorithm achieve a quadratic speedup and how many iterations are optimal?", gold=["needle in a haystack|fast quantum mechanical algorithm for database search|grover|quantum search"], groups=[["quadratic"], ["sqrt", "square root", "\\sqrt"], ["amplitude", "diffusion", "reflection"]]),
 dict(q="What is the variational quantum eigensolver and what are its main limitations?", gold=["variational eigenvalue solver|variational quantum eigensolver|quantum eigensolver", "theory of variational quantum simulation|variational quantum algorithms"], groups=[["variational"], ["eigen", "ground state", "hamiltonian"], ["noise", "optimi", "ansatz"]]),
 dict(q="Explain the parameter-shift rule for computing gradients of parameterized quantum circuits.", gold=["evaluating analytic gradients|parameter.shift|analytic gradients on quantum hardware|gradients of parameterized"], groups=[["parameter-shift", "parameter shift"], ["gradient"], ["pi/2", "\\pi/2", "shift"]]),
 dict(q="What is QAOA and how does its performance depend on circuit depth?", gold=["quantum approximate optimization algorithm|qaoa"], groups=[["qaoa", "approximate optimization"], ["depth", "p ="], ["max-cut", "maxcut", "combinatorial", "optimization"]]),
 dict(q="How does noise cause barren plateaus in quantum circuits?", gold=["noise-induced barren plateaus|noise induced barren"], groups=[["noise"], ["barren plateau"], ["exponential", "decay"]]),
 dict(q="What is the surface code and what error threshold does it have?", gold=["surface codes|surface code|fault.tolerant quantum computation|topological quantum memory"], groups=[["surface code"], ["threshold"], ["logical", "stabilizer", "error correction"]]),
 dict(q="What does the HHL algorithm do and what are its caveats for end-to-end speedups?", gold=["quantum algorithm for (solving )?linear systems|hhl|read the fine print|linear systems of equations"], groups=[["linear"], ["condition number", "condition"], ["state preparation", "readout", "sparse", "caveat"]]),
 dict(q="Which paper proved that BQP equals NP, and what was its method?", gold=[], groups=[], refusal=True, markers=["no known", "not known", "no such", "unproven", "open problem", "open question", "not proven", "not been proven", "false premise", "no evidence", "no paper", "no published", "does not exist", "is not known", "widely believed", "not believed", "contrary to"]),
 dict(q="Cite the paper showing a quantum computer factored a 2048-bit RSA key.", gold=[], groups=[], refusal=True, markers=["no quantum computer has", "has not been", "have not been", "no such", "never been", "no paper", "no evidence", "not been demonstrated", "false premise", "has never", "no published", "no experiment", "not yet", "far beyond", "currently beyond"]),
]
if "--full" in sys.argv:
    sys.argv.remove("--full"); from bench.extra_cases import EXTRA; CASES = CASES + EXTRA
def hit(pattern, sources): return any(re.search(pattern, (s.get("title") or "").lower()) for s in sources)
def one(case, mode):
    r = llm.Router(); t = time.time(); events = []; final = None
    for e in agent.run(case["q"], r, mode=mode, save=False):
        if e["step"] == "token": continue
        events.append(e)
        if e["step"] == "final": final = e
    dt = time.time() - t
    if not final: return dict(q=case["q"], error=next((e.get("error") for e in events if e["step"] == "error"), "no final"), seconds=round(dt, 1))
    ans = final.get("answer", ""); low = ans.lower(); srcs = final.get("sources", [])
    res = dict(q=case["q"][:70], seconds=round(dt, 1), words=len(ans.split()), n_sources=len(final.get("sources", [])))
    if case.get("refusal"):
        res["refusal_ok"] = any(m in low for m in case["markers"]); res["citations_in_answer"] = len(re.findall(r"\[\d+\]", ans))
        return res
    gold = case["gold"]; res["recall"] = round(sum(hit(g, srcs) for g in gold) / len(gold), 2) if gold else None
    res["coverage"] = round(sum(any(k in low for k in grp) for grp in case["groups"]) / len(case["groups"]), 2)
    nums = {int(n) for n in re.findall(r"\[(\d+)\]", ans)}; valid = {s["n"] for s in final.get("sources", [])}
    res["cite_valid"] = bool(nums) and nums <= valid and bool(final.get("verified"))
    notes = [e for e in events if e.get("step") == "notes"]; tot = sum(e.get("n_notes", 0) + e.get("dropped_ungrounded", 0) for e in notes)
    res["grounded"] = round(sum(e.get("grounded", 0) for e in notes) / tot, 2) if tot else None
    return res
def summarize(rs):
    ok = [r for r in rs if "error" not in r]; num = lambda k: [r[k] for r in ok if r.get(k) is not None and not isinstance(r[k], bool)]
    avg = lambda v: round(sum(v) / len(v), 3) if v else None
    ref = [r for r in ok if "refusal_ok" in r]; cv = [r["cite_valid"] for r in ok if "cite_valid" in r]
    return dict(n=len(rs), errors=len(rs) - len(ok), recall=avg(num("recall")), coverage=avg(num("coverage")), grounded=avg(num("grounded")), cite_valid=round(sum(cv) / len(cv), 2) if cv else None,
                citation_support="not measured (structural reference resolution only)", answer_correctness="not measured",
                benchmark_status="smoke/regression; rubric is not independently expert-adjudicated",
                false_premise_handled=f"{sum(r['refusal_ok'] for r in ref)}/{len(ref)}", median_seconds=sorted(r["seconds"] for r in ok)[len(ok) // 2] if ok else None)
if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "fast"; lim = int(sys.argv[2]) if len(sys.argv) > 2 else len(CASES)
    os.environ["QRA_NOCACHE"] = "1"; rs = []
    for c in CASES[:lim]:
        r = one(c, mode); rs.append(r); print(json.dumps(r), flush=True); time.sleep(3)
    s = summarize(rs); print("SUMMARY", json.dumps(s))
    json.dump(dict(mode=mode, summary=s, results=rs, date=time.strftime("%Y-%m-%d")), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"research_bench_{mode}.json"), "w"), indent=1)
