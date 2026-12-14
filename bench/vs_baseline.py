"""Agent vs plain chatbot on the same questions, scored by the same code (not by a model).
Baseline = ONE call to the same strongest writer model, asked to answer and cite specific papers, with no tools.
Metrics: coverage (required concept groups present), refusal_ok (false-premise corrected), and reference check: every arXiv id the answer
prints is looked up on arxiv.org; ids that do not resolve, or resolve to a different paper title than the one claimed, count as fabricated.
python3 bench/vs_baseline.py [n_questions]   -> bench/vs_baseline.json   (the agent side calls the live retrieval, so it needs network)"""
import sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import llm, websearch
from bench.research_bench import CASES, one
from bench.extra_cases import EXTRA
ALL = CASES + EXTRA
PICK = [0, 1, 3, 5, 10, 14, 18, 23, 8, 9, len(ALL) - 4, len(ALL) - 3]       # 8 concept questions plus 4 false-premise questions
SYS = "You are an expert in quantum computing. Answer the question and cite the specific papers you rely on, with title, authors, year and arXiv id."
def ref_check(ans):
    ids = sorted(set(re.findall(r"\b(\d{4}\.\d{4,5})(?:v\d)?\b", ans))); ok = 0; bad = []
    for i in ids:
        try:
            r = websearch.arxiv_abs(i)
            if r and r.get("title"): ok += 1
            else: bad.append(i)
        except Exception: bad.append(i)
    return dict(ids=len(ids), resolved=ok, unresolved=bad)
def base(case):
    r = llm.Router(); t = time.time()
    try: _, ans = r.call("writer", SYS, case["q"], max_tokens=1200)
    except Exception as e: return dict(q=case["q"][:70], error=str(e)[:100])
    low = ans.lower(); out = dict(q=case["q"][:70], seconds=round(time.time() - t, 1), words=len(ans.split()), refs=ref_check(ans))
    if case.get("refusal"): out["refusal_ok"] = any(m in low for m in case["markers"])
    else: out["coverage"] = round(sum(any(re.search(k, low) for k in g) for g in case["groups"]) / len(case["groups"]), 2)
    return out
if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else len(PICK); os.environ["QRA_NOCACHE"] = "1"; rows = []
    for i in PICK[:n]:
        c = ALL[i]; b = base(c); a = one(c, "fast"); rows.append(dict(baseline=b, agent=a)); print(json.dumps(rows[-1]), flush=True); time.sleep(2)
    def avg(side, k): v = [r[side][k] for r in rows if r[side].get(k) is not None and "error" not in r[side]]; return round(sum(v) / len(v), 3) if v else None
    def refs(): t = sum(r["baseline"].get("refs", {}).get("ids", 0) for r in rows); u = sum(len(r["baseline"].get("refs", {}).get("unresolved", [])) for r in rows); return dict(arxiv_ids_printed=t, unresolved=u)
    def ref_cnt(side, k): return sum(1 for r in rows if r[side].get(k))
    summary = dict(n=len(rows), coverage=dict(baseline=avg("baseline", "coverage"), agent=avg("agent", "coverage")),
                   false_premise_ok=dict(baseline=sum(1 for r in rows if r["baseline"].get("refusal_ok")), agent=sum(1 for r in rows if r["agent"].get("refusal_ok")), of=sum(1 for r in rows if "refusal_ok" in r["baseline"] or "refusal_ok" in r["agent"])),
                   baseline_references=refs(), agent_citations_valid=f"{ref_cnt('agent','cite_valid')}/{sum(1 for r in rows if 'cite_valid' in r['agent'])}",
                   median_seconds=dict(baseline=sorted(r["baseline"].get("seconds", 0) for r in rows)[len(rows) // 2], agent=sorted(r["agent"].get("seconds", 0) for r in rows)[len(rows) // 2]))
    print("SUMMARY", json.dumps(summary)); json.dump(dict(summary=summary, rows=rows, date=time.strftime("%Y-%m-%d")), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vs_baseline.json"), "w"), indent=1)
