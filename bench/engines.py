"""Stress-test engines: time-to-first-token, total latency, tokens/s, JSON validity, and 6-way concurrency.
python3 bench/engines.py groq:openai/gpt-oss-20b gemini:gemini-2.5-flash ...   -> bench/engines.json"""
import sys, os, time, json, statistics as st
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from concurrent.futures import ThreadPoolExecutor
import llm
from agent import _json
SYS = "You are a quantum computing assistant. Answer precisely."
P_PROSE = "In 90 words, explain why Grover's algorithm needs about (pi/4)*sqrt(N) iterations."
P_JSON = 'Return JSON only: {"n":3,"gates":[{"g":"h","q":[0]},{"g":"cx","q":[0,1]}]}-style circuit (gates h,x,cx; q is a list) that prepares a 3-qubit GHZ state using only nearest-neighbour cx.'
def one(p, prompt, mt=300):
    t = time.time(); first = None; out = ""
    try:
        for ch in p.stream(SYS, prompt, max_tokens=mt, temperature=0.2):
            if ch and first is None: first = time.time() - t
            out += ch or ""
    except Exception as e: return dict(err=f"{type(e).__name__}: {str(e)[:90]}")
    dt = time.time() - t; return dict(ttft=first or dt, total=dt, chars=len(out), tps=len(out) / 4 / max(dt - (first or 0), 0.05), out=out)
def bench(spec):
    p = llm.make(spec)
    if not p.available(): return dict(spec=spec, err="not available")
    r = [one(p, P_PROSE) for _ in range(3)]; j = [one(p, P_JSON) for _ in range(3)]
    ok = [x for x in r + j if "err" not in x]
    if not ok: return dict(spec=spec, err=(r + j)[0].get("err"))
    valid = sum(1 for x in j if "err" not in x and (lambda d: d and isinstance(d.get("gates"), list))(_json(x["out"], None)))
    with ThreadPoolExecutor(6) as ex: t = time.time(); c = list(ex.map(lambda _: one(p, P_PROSE), range(6))); cw = time.time() - t
    cok = [x for x in c if "err" not in x]
    return dict(spec=spec, ttft_p50=round(st.median(x["ttft"] for x in ok), 2), total_p50=round(st.median(x["total"] for x in ok), 2), tok_per_s=round(st.median(x["tps"] for x in ok)),
                json_valid=f"{valid}/3", conc6_wall=round(cw, 1), conc6_ok=f"{len(cok)}/6", conc6_err=next((x["err"] for x in c if "err" in x), None))
if __name__ == "__main__":
    specs = sys.argv[1:]; res = []
    for s in specs:
        r = bench(s); res.append(r); print(json.dumps(r), flush=True)
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "engines.json"), "w"), indent=1)
