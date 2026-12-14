"""Score a local MLX model (optionally with LoRA adapter) on the held-out eval set. Simulator/exact-match is the judge.
python3 train/eval_mlx.py Qwen/Qwen2.5-1.5B-Instruct [adapter_dir] [N]"""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from mlx_lm import load, generate
from agent import _json
from verify import check
model_id = sys.argv[1]; adapter = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None; N = int(sys.argv[3]) if len(sys.argv) > 3 else 60
model, tok = load(model_id, adapter_path=adapter)
rows = [json.loads(l) for l in open(os.path.join(HERE, "data", "eval.jsonl"))][:N]
def judge(r, out):
    j = _json(out, None); m = r["meta"]
    if j is None: return "bad_json"
    if r["task"] == "circuit": return "ok" if check(m, j)["correct"] else "wrong"
    if r["task"] == "spec": return "ok" if j.get("experiment") == m["experiment"] and (m["experiment"] is None or j.get("claim", {}).get("type") == m["claim"]["type"]) else "wrong"
    return "ok" if j.get("kind") == m["kind"] and all(str((j.get("params") or {}).get(k)) == str(v) for k, v in m["params"].items()) else "wrong"
res = {}; t0 = time.time(); lat = []
for r in rows:
    p = tok.apply_chat_template([{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"]}], add_generation_prompt=True, tokenize=False)
    t = time.time(); out = generate(model, tok, prompt=p, max_tokens=1400, verbose=False); lat.append(time.time() - t)
    b = res.setdefault(r["task"], dict(ok=0, n=0, bad_json=0)); b["n"] += 1; v = judge(r, out); b["ok"] += v == "ok"; b["bad_json"] += v == "bad_json"
tot = sum(b["ok"] for b in res.values()); n = sum(b["n"] for b in res.values())
print(json.dumps(dict(model=model_id, adapter=adapter, n=n, accuracy=round(tot / n, 3), by_task={k: f"{b['ok']}/{b['n']} (bad_json {b['bad_json']})" for k, b in res.items()}, sec_per_call=round(sum(lat) / len(lat), 2)), indent=1))
