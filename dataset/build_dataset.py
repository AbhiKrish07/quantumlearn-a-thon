"""Builds the Qubit Research evaluation dataset from the repo's own benchmark, training and test files.
Run from qra/:  python3 dataset/build_dataset.py     (no network, no model calls; it only repackages existing files)"""
import json, os, re, sys, shutil, unittest, io
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
def jl(name, rows):
    with open(os.path.join(HERE, name), "w", encoding="utf-8") as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{name}: {len(rows)} rows")
from bench import research_bench as rb, extra_cases as ec
cases = list(rb.CASES) + list(ec.EXTRA)
res = json.load(open(os.path.join(ROOT, "bench/research_bench_fast.json")))
qs, rs = [], []
for i, c in enumerate(cases):
    qid = f"q{i+1:03d}"; fp = bool(c.get("refusal"))
    qs.append(dict(id=qid, question=c["q"], kind="false_premise" if fp else "concept", gold_title_patterns=c.get("gold", []), concept_groups=c.get("groups", []), false_premise_markers=c.get("markers", []),
                   provenance="drafted by the assistant, not reviewed by a domain expert" , needs_expert_review=True))
    r = res["results"][i] if i < len(res["results"]) else None
    if r:
        ok = c["q"].startswith(r["q"][:60]); rs.append(dict(id=qid, question_prefix_matches=ok, **{k: v for k, v in r.items() if k != "q"}))
jl("questions.jsonl", qs); jl("results_agent.jsonl", rs)
json.dump(dict(run=res.get("date"), mode=res.get("mode"), summary=res["summary"]), open(os.path.join(HERE, "results_summary.json"), "w"), indent=1)
vb = json.load(open(os.path.join(ROOT, "bench/vs_baseline.json")))
jl("results_vs_baseline.jsonl", [dict(id=f"v{i+1:02d}", **r) for i, r in enumerate(vb["rows"])])
json.dump(vb["summary"], open(os.path.join(HERE, "results_vs_baseline_summary.json"), "w"), indent=1)
for n in ("train", "valid", "eval"): shutil.copy(os.path.join(ROOT, f"train/data/{n}.jsonl"), os.path.join(HERE, f"planner_{n}.jsonl"))
ev = {k: json.load(open(os.path.join(ROOT, f"train/eval_{k}.json"))) for k in ("base", "tuned") if os.path.exists(os.path.join(ROOT, f"train/eval_{k}.json"))}
json.dump(ev, open(os.path.join(HERE, "planner_eval_results.json"), "w"), indent=1)
tests = []
def walk(s):
    for t in s:
        if isinstance(t, unittest.TestSuite): walk(t)
        else:
            m = getattr(t, t._testMethodName); tests.append(dict(id=t.id().replace("tests.", ""), module=t.__class__.__module__.split(".")[-1], case=t.__class__.__name__, name=t._testMethodName, checks=(m.__doc__ or "").strip()))
sys.path.insert(0, os.path.join(ROOT, "tests")); walk(unittest.defaultTestLoader.discover(os.path.join(ROOT, "tests")))
jl("unit_tests.jsonl", tests)
jl("hardware_runs.jsonl", [dict(id="hw001", backend="IQM Garnet (IQM Resonance)", qubits=2, shots=100, circuit="h q0; cx q0 q1; measure", counts={"00": 52, "11": 45, "01": 1, "10": 2}, bell_fraction=0.97,
    note="Single confirmed test job, 14 Dec 2026; only a Bell pair was run on real hardware.")])
os.makedirs(os.path.join(HERE, "demo_runs"), exist_ok=True)
for f in sorted(os.listdir(os.path.join(ROOT, "runs"))):
    if re.match(r"17972\d+-.*\.json$", f): shutil.copy(os.path.join(ROOT, "runs", f), os.path.join(HERE, "demo_runs", f))
print("demo_runs:", len(os.listdir(os.path.join(HERE, "demo_runs"))))
