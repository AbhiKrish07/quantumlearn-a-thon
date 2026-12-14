import sys, json, argparse
from agent import run
from llm import Router
ap = argparse.ArgumentParser(); ap.add_argument("question", nargs="*"); ap.add_argument("--mode", choices=["shallow", "deep"]); ap.add_argument("--fixtures"); a = ap.parse_args()
q = " ".join(a.question) or "How does circuit depth affect trainability of variational quantum circuits?"
r = Router()
for role, c in r.status().items(): print(f"{role:<10}", " > ".join(("✓" if x["ok"] else "✗") + x["model"] for x in c))
print()
for e in run(q, r, a.mode, json.load(open(a.fixtures)) if a.fixtures else None):
    if e["step"] == "final":
        print(f"\n{'=' * 70}\n{e['answer']}\n\nverified={e['verified']} mode={e.get('mode')} workflow={e.get('workflow')} models={e.get('models')}\nSOURCES")
        for s in e["sources"]: print(f" [{s['n']}] {s['title']} ({s['year']}) {s['url']}")
    else: print(f"[{e['t']:>6}s] {e['agent']:<16} {e['step']:<9}", {k: v for k, v in e.items() if k not in ("agent", "step", "t")})
