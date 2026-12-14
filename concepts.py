"""Concept library behind the Library screen. Source status is verified by retrieval: a concept is 'Verified' only if a search finds
a paper matching a key author surname and year; otherwise 'Needs source'. Understanding is the user's own self-rating."""
import json, os, re, time, threading
import tools
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", "concepts.json"); LOCK = threading.Lock()
SEED = [
 dict(name="Barren plateaus", field="Variational", papers=[("McClean", 2018, "barren plateaus in quantum neural network training landscapes"), ("Cerezo", 2021, "cost function dependent barren plateaus shallow parametrized quantum circuits")], understanding="Learning", experiment="barren_plateau",
      blurb="As circuit depth and qubit count grow, gradients of random variational circuits can shrink exponentially, which makes training stall. The agent can test this by sweeping depth and measuring gradient variance."),
 dict(name="Grover amplitude amplification", field="Algorithms", papers=[("Grover", 1996, "fast quantum mechanical algorithm for database search")], understanding="Mastered", experiment="grover_curve",
      blurb="Grover's search finds a marked item among N in about (pi/4)*sqrt(N) iterations. Success probability rises and then falls, so stopping at the right iteration matters."),
 dict(name="GHZ state", field="Entanglement", papers=[("Greenberger", 1989, "going beyond Bell's theorem")], understanding="Mastered", experiment="noise_sweep",
      blurb="An n-qubit GHZ state (|0...0> + |1...1>)/sqrt(2) is maximally entangled. Its fidelity falls quickly with gate noise as the CNOT chain grows."),
 dict(name="Parameter-shift rule", field="Variational", papers=[("Schuld", 2019, "evaluating analytic gradients on quantum hardware")], understanding="Learning", experiment="vqe",
      blurb="Exact gradients of a parameterized gate can be computed from two circuit evaluations shifted by pi/2, with no finite-difference error."),
 dict(name="Qubit routing and SWAP insertion", field="Transpilation", papers=[("Li", 2019, "tackling the qubit mapping problem for NISQ-era quantum devices")], understanding="To learn", experiment=None,
      blurb="Hardware with limited connectivity needs SWAP gates to bring qubits together. Each SWAP costs three CNOTs, so routing choices dominate circuit error."),
 dict(name="Zero-noise extrapolation", field="Error mitigation", papers=[("Temme", 2017, "error mitigation for short-depth quantum circuits")], understanding="To learn", experiment=None,
      blurb="Run the circuit at several amplified noise levels and extrapolate the observable back to zero noise."),
]
def _load():
    if os.path.exists(PATH):
        try: return json.load(open(PATH))
        except Exception: pass
    items = [dict(id=re.sub(r"\W+", "-", s["name"].lower()).strip("-"), name=s["name"], field=s["field"], papers=[dict(author=a, year=y, query=q) for a, y, q in s["papers"]], source="unchecked", understanding=s["understanding"], experiment=s["experiment"], blurb=s["blurb"]) for s in SEED]
    _save(items); return items
def _save(items): os.makedirs(os.path.dirname(PATH), exist_ok=True); json.dump(items, open(PATH, "w"), indent=1)
def label(p): return f"{p['author']} et al. {p['year']}" if p["author"] not in ("Grover",) else f"{p['author']} {p['year']}"
def list_all():
    with LOCK: return [dict(c, key_papers=[label(p) for p in c["papers"]]) for c in _load()]
def check(c):
    """Verified only if a real search hit matches an author surname + year (+/-0) for every key paper that has an author."""
    ok = []
    for p in c["papers"]:
        hit = False
        try:
            for r in tools.search_openalex(p["query"], 5) + tools.search_arxiv(p["query"], 4):
                a = " ".join(r.get("authors", [])).lower()
                if p["author"].lower() in a and abs((r.get("year") or 0) - p["year"]) <= 1: hit = True; break
        except Exception: pass
        ok.append(hit)
    return "verified" if ok and all(ok) else "partial" if any(ok) else "needs_source"
def verify(cid):
    with LOCK: items = _load()
    c = next((x for x in items if x["id"] == cid), None)
    if not c: return None
    st = check(c)
    with LOCK:
        items = _load()
        for x in items:
            if x["id"] == cid: x["source"] = st; x["checked"] = time.strftime("%Y-%m-%d")
        _save(items)
    return st
def add(name, field="General", blurb="", query=""):
    with LOCK:
        items = _load(); cid = re.sub(r"\W+", "-", name.lower()).strip("-")[:60]
        if any(x["id"] == cid for x in items): return cid
        items.append(dict(id=cid, name=name, field=field, papers=[], source="needs_source", understanding="To learn", experiment=None, blurb=blurb or "Added by you. Ask in chat to research it with sources.", query=query)); _save(items); return cid
def set_understanding(cid, level):
    with LOCK:
        items = _load()
        for x in items:
            if x["id"] == cid and level in ("To learn", "Learning", "Mastered"): x["understanding"] = level
        _save(items)
