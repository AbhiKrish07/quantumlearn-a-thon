"""Turns real agent runs into supervised examples for the planner/query steps.
Reads runs/*-research.json, keeps only runs that finished with verified citations and at least 3 sources, and writes
train/data/real_runs.jsonl as {"question", "sub_questions", "queries"} using the stored workflow trace when present.
Run after a batch of real use; then merge into train/make_dataset.py output before fine-tuning (train/finetune_mlx.sh).
python3 train/collect_runs.py"""
import json, glob, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out, seen = [], set()
for f in sorted(glob.glob(os.path.join(ROOT, "runs", "*-research.json"))):
    try: d = json.load(open(f)); p = d["payload"]
    except Exception: continue
    q = p.get("question") or d.get("title"); wf = p.get("workflow") or []
    if not q or q in seen or not p.get("verified") or len(p.get("sources", [])) < 3: continue
    plan = p.get("plan")   # stored by agent.py since this version; older runs have none
    if not plan: continue
    seen.add(q); out.append(dict(question=q, sub_questions=plan["sub_questions"], math_concepts=plan.get("math_concepts") or [], experiment=plan.get("experiment"), seminal=plan.get("seminal") or []))
os.makedirs(os.path.join(ROOT, "train", "data"), exist_ok=True)
with open(os.path.join(ROOT, "train", "data", "real_runs.jsonl"), "w") as fh:
    for r in out: fh.write(json.dumps(r) + "\n")
print(f"{len(out)} verified real runs written to train/data/real_runs.jsonl (of {len(glob.glob(os.path.join(ROOT,'runs','*-research.json')))} saved research runs)")
