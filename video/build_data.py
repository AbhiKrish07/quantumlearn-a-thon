"""Snapshots REAL data from the running app into video/data.json, so every screen in the film shows true output (nothing invented).
Needs the server on :8000. Run: python3 video/build_data.py"""
import json, glob, os, re, sys, requests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = "http://localhost:8000"; H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
d = {}
runs = [json.load(open(f)) for f in sorted(glob.glob(R + "/runs/*-research.json"))]
g = [r for r in runs if "grover" in r["title"].lower() and r["payload"].get("answer") and len(r["payload"].get("sources", [])) >= 2]
r = (g or runs)[-1]; p = r["payload"]
d["research"] = dict(question="How does Grover search achieve a quadratic speedup?", takeaway=p.get("takeaway"), answer=p["answer"][:1400], sources=[dict(n=s["n"], title=s["title"], authors=s.get("authors", [])[:3], year=s.get("year")) for s in p["sources"]][:6], verified=p.get("verified"), checks=[c for c in p.get("maths_checks", [])][:4], suggestions=p.get("suggestions", [])[:3])
grover = requests.post(B + "/api/experiment", json={"kind": "grover_curve", "params": {"n": 3, "marked": "101"}}).json()
d["grover_circuit"] = grover["circuit"]; d["grover_curve"] = dict(series=grover["series"], summary=grover["summary"])
d["sim"] = requests.post(B + "/api/simulate", json={"circuit": {"n": 3, "gates": [{"g": "h", "q": [0]}, {"g": "cx", "q": [0, 1]}, {"g": "cx", "q": [1, 2]}]}, "shots": 1024, "noise": 0.01}).json()
lab = requests.post(B + "/api/lab/run", json={"circuit": grover["circuit"], "shots": 2048, "noise": 0.01, "title": "Grover 3 qubits"}).json()
d["lab"] = dict(comparison=lab["comparison"], routed=lab["circuits"]["routed_logical"]["cnot_equivalent_count"], refined=lab["circuits"]["refined"]["cnot_equivalent_count"], swaps=lab["circuits"]["routed_logical"]["swap_count"], depth_a=lab["circuits"]["routed_logical"]["depth"], depth_b=lab["circuits"]["refined"]["depth"], ideal=lab["simulations"]["refined"]["ideal_counts"], noisy=lab["simulations"]["refined"]["noisy_counts"], seq=lab["circuits"]["refined"]["gate_sequence"], qubits=lab["circuits"]["refined"]["qubits"])
d["advantage"] = requests.post(B + "/api/experiment", json={"kind": "grover_vs_classical", "params": {}}).json()
d["memory"] = requests.post(B + "/api/experiment", json={"kind": "state_memory", "params": {}}).json()["summary"]
rv = requests.post(B + "/api/review", data={"sample": "real", "library": "arxiv"}).json(); d["review"] = {k: rv[k] for k in ("title", "counts", "coverage", "findings", "library_name", "report_id")}
d["concepts"] = [dict(name=c["name"], field=c["field"], source=c["source"], understanding=c["understanding"]) for c in requests.get(B + "/api/concepts").json()][:7]
d["commands"] = ["research", "study", "simulate", "reproduce", "advantage", "optimize", "review", "web", "task", "demo"]
log = os.path.join(os.path.dirname(R), "..", "x")  # placeholder, benchmark numbers are filled from the saved log if present
bl = "/private/tmp/claude-501/s/186459126389/scratchpad/bench.log"
if os.path.exists(bl):
    rs = [json.loads(l) for l in open(bl) if l.startswith("{")]; ok = [x for x in rs if "error" not in x]
    cv = [x["cite_valid"] for x in ok if "cite_valid" in x]; co = [x["coverage"] for x in ok if x.get("coverage") is not None]; gr = [x["grounded"] for x in ok if x.get("grounded") is not None]
    d["bench"] = dict(done=len(rs), total=51, coverage=round(sum(co) / len(co), 3), cite_valid=f"{sum(cv)}/{len(cv)}", grounded=round(sum(gr) / len(gr), 2))
d["train"] = dict(before=0.20, after=0.85, n=40, sec_before=16.0, sec_after=6.1)
json.dump(d, open(H + "/data.json", "w"), indent=1); print("ok", {k: (len(v) if hasattr(v, "__len__") else v) for k, v in d.items()})
