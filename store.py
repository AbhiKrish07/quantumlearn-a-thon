"""Run library: persists every run, supports listing, side-by-side comparison, and notebook export with seeds/versions."""
import os, io, json, time, platform, sys, glob
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs")
def save(kind, title, payload):
    os.makedirs(ROOT, exist_ok=True); ms = int(time.time()*1000)
    while os.path.exists(os.path.join(ROOT, f"{ms}-{kind}.json")): ms += 1          # two saves in the same millisecond must not overwrite each other
    rid = f"{ms}-{kind}"
    json.dump(dict(id=rid, kind=kind, title=title, created=time.time(), payload=payload), open(os.path.join(ROOT, rid + ".json"), "w"))
    return rid
def get(rid):
    p = os.path.join(ROOT, os.path.basename(rid) + ".json"); return json.load(open(p)) if os.path.exists(p) else None
def listing(limit=60):
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "*.json")), reverse=True)[:limit]:
        try:
            d = json.load(open(f))
            if "id" in d: out.append(dict(id=d["id"], kind=d["kind"], title=d["title"], created=d["created"]))
        except Exception: pass
    return out
def compare(ids):
    runs = [r for r in (get(i) for i in ids) if r]; rows = []
    for r in runs:
        p = r["payload"]; m = {}
        if r["kind"] == "experiment": m = dict(p.get("params", {}), summary=p.get("summary"), final=(p["series"][0]["y"][-1] if p.get("series") and p["series"][0].get("y") else None))
        elif r["kind"] == "reproduce": m = dict(verdict=p.get("verdict"), claim=(p.get("spec") or {}).get("claim"), measured=p.get("measured"))
        elif r["kind"] == "circuit": m = dict(gates=len(p.get("circuit", {}).get("gates", [])), depth=p.get("stats", {}).get("depth"), cx=p.get("stats", {}).get("cx"))
        elif r["kind"] == "optimize": m = dict(before_cx=p["before"]["cx"], after_cx=p["after"]["cx"], equivalent=p["equivalent"])
        rows.append(dict(id=r["id"], kind=r["kind"], title=r["title"], metrics=m, series=p.get("series")))
    keys = sorted({k for r in rows for k in r["metrics"]})
    return dict(runs=rows, keys=keys)

def _cell(kind, src): return {"cell_type": kind, "metadata": {}, "source": src.splitlines(True), **({"outputs": [], "execution_count": None} if kind == "code" else {})}
def notebook(rid):
    r = get(rid)
    if not r: return None
    p, c = r["payload"], []
    env = dict(python=sys.version.split()[0], numpy=np.__version__, platform=platform.platform(), created=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["created"])), run_id=r["id"])
    c.append(_cell("markdown", f"# {r['title']}\n\nExported from Qubit Research. Everything below re-runs offline with only numpy.\n\n**Provenance**: `{json.dumps(env)}`\n"))
    c.append(_cell("code", "import numpy as np, json\nSEED = " + str(p.get("seed", 1234)) + "\nnp.random.seed(SEED)\n"))
    if r["kind"] == "experiment" or p.get("params"):
        c.append(_cell("markdown", f"## Parameters\n```json\n{json.dumps(p.get('params', {}), indent=1)}\n```\n\n{p.get('summary', '')}"))
        for s in p.get("series", [])[:4]:
            c.append(_cell("code", f"x = {json.dumps(s['x'])}\ny = {json.dumps(s['y'])}   # {s.get('label','')}\nprint(list(zip(x, y))[:8])"))
    if p.get("circuit"):
        c.append(_cell("markdown", "## Circuit"))
        c.append(_cell("code", "circuit = " + json.dumps(p["circuit"]) + "\n# minimal statevector simulator\nimport math\nH=np.array([[1,1],[1,-1]])/math.sqrt(2); X=np.array([[0,1],[1,0]]); Z=np.diag([1,-1])\ndef apply(psi,U,qs,n):\n    psi=psi.reshape([2]*n); k=len(qs); U=U.reshape([2]*(2*k))\n    psi=np.tensordot(U,psi,axes=(list(range(k,2*k)),qs)); return np.moveaxis(psi,list(range(k)),qs).reshape(-1)\nCX=np.eye(4)[[0,1,3,2]]\npsi=np.zeros(2**circuit['n'],complex); psi[0]=1\nfor g in circuit['gates']:\n    q=g['q']\n    if g['g']=='h': psi=apply(psi,H,q,circuit['n'])\n    elif g['g']=='x': psi=apply(psi,X,q,circuit['n'])\n    elif g['g']=='z': psi=apply(psi,Z,q,circuit['n'])\n    elif g['g']=='cx': psi=apply(psi,CX.reshape(4,4),q,circuit['n'])\nprint(np.round(np.abs(psi)**2,4))"))
    if p.get("answer"):
        c.append(_cell("markdown", "## Report\n" + p["answer"]))
        for m in p.get("maths_checks", []): c.append(_cell("markdown", f"- {'PASS' if m.get('ok') else 'FAIL' if m.get('ok') is False else 'n/a'}: {m.get('statement')}"))
    c.append(_cell("markdown", "## Raw result\n```json\n" + json.dumps({k: v for k, v in p.items() if k not in ("answer",)}, default=str)[:6000] + "\n```"))
    return {"cells": c, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "qra": env}, "nbformat": 4, "nbformat_minor": 5}

# ---------------- PDF report ----------------
def _md_html(t):
    import html, re
    out, lst = [], False
    for ln in (t or "").splitlines():
        e = html.escape(ln)
        e = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", e); e = re.sub(r"`([^`]+)`", r"<code>\1</code>", e)
        e = re.sub(r"\$\$?([^$]+)\$\$?", r"<i><code>\1</code></i>", e)
        if re.match(r"^\s*[-*] ", ln) or re.match(r"^\s*\d+\. ", ln):
            if not lst: out.append("<ul>"); lst = True
            out.append("<li>" + re.sub(r"^\s*([-*]|\d+\.) ", "", e) + "</li>"); continue
        if lst: out.append("</ul>"); lst = False
        m = re.match(r"^(#{1,4}) (.*)", e)
        if m: out.append(f"<h{min(len(m.group(1)) + 1, 4)}>{m.group(2)}</h{min(len(m.group(1)) + 1, 4)}>")
        elif e.strip(): out.append("<p>" + e + "</p>")
    if lst: out.append("</ul>")
    return "\n".join(out)

def report_pdf(rid):
    import fitz, html
    r = get(rid)
    if not r: return None
    p = r["payload"]; body = p.get("answer") or p.get("report") or p.get("summary") or ""
    if isinstance(body, dict): body = json.dumps(body, indent=1)
    srcs = "".join(f"<li>[{s.get('n')}] {html.escape(s.get('title',''))} <i>{html.escape(', '.join(s.get('authors') or [])[:80])} {s.get('year') or ''}</i> {html.escape(s.get('url',''))}</li>" for s in p.get("sources", []))
    chk = "".join(f"<li>{'PASS' if m.get('ok') else 'FAIL' if m.get('ok') is False else 'n/a'}: {html.escape(m.get('statement',''))} ({html.escape(m.get('method',''))})</li>" for m in p.get("maths_checks", []))
    env = f"Run {rid} | {time.strftime('%Y-%m-%d %H:%M', time.localtime(r['created']))} | python {sys.version.split()[0]} | numpy {np.__version__}"
    doc = f"""<html><body style="font-family:sans-serif;font-size:10pt"><h1>{html.escape(r['title'])}</h1><p><i>{env}</i></p>
    {'<p><b>Citations verified:</b> ' + ('yes' if p.get('verified') else 'not fully') + '</p>' if 'verified' in p else ''}{_md_html(body)}
    {('<h2>Sources</h2><ul>' + srcs + '</ul>') if srcs else ''}{('<h2>Computed checks</h2><ul>' + chk + '</ul>') if chk else ''}
    <p><i>Simulation results come from a classical simulator, not quantum hardware.</i></p></body></html>"""
    buf = io.BytesIO(); w = fitz.DocumentWriter(buf); story = fitz.Story(doc); mediabox = fitz.paper_rect("a4"); where = mediabox + (50, 50, -50, -50)
    more = True
    while more:
        dev = w.begin_page(mediabox); more, _ = story.place(where); story.draw(dev); w.end_page()
    w.close(); return buf.getvalue()


# ---------------- share links ----------------
SHARES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", "shares.json")
def share(rid):
    """Create (or reuse) an unguessable read-only link token for a saved run. Anyone with the link can read it."""
    import secrets
    if not get(rid): return None
    m = json.load(open(SHARES)) if os.path.exists(SHARES) else {}
    for t, r in m.items():
        if r == rid: return t
    t = secrets.token_urlsafe(9); m[t] = rid; json.dump(m, open(SHARES, "w")); return t
def shared(token):
    m = json.load(open(SHARES)) if os.path.exists(SHARES) else {}
    return get(m[token]) if token in m else None
def unshare(rid):
    m = json.load(open(SHARES)) if os.path.exists(SHARES) else {}
    m = {t: r for t, r in m.items() if r != rid}; json.dump(m, open(SHARES, "w"))
def share_html(r):
    import html
    p = r["payload"]; body = p.get("answer") or p.get("report") or ""
    srcs = "".join(f'<li>[{s.get("n")}] {html.escape(s.get("title",""))} <small>{html.escape(", ".join(s.get("authors") or [])[:80])} {s.get("year") or ""}</small></li>' for s in p.get("sources", []))
    chk = "".join(f"<li>{'PASS' if m.get('ok') else 'FAIL' if m.get('ok') is False else 'n/a'}: {html.escape(m.get('statement',''))}</li>" for m in p.get("maths_checks", []))
    return f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{html.escape(r['title'])}</title>
<style>body{{font:16px/1.65 -apple-system,Inter,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;color:#17181c}}small{{color:#767988}}h1{{font-size:24px}}li{{margin:4px 0}}.b{{background:#f4f4f7;border-radius:10px;padding:10px 14px;font-size:13px;color:#555}}</style>
<h1>{html.escape(r['title'])}</h1><p class=b>Shared from Qubit Research, read-only. {'Citations verified.' if p.get('verified') else 'Citations not fully verified.' if 'verified' in p else ''} Simulation results come from a classical simulator, not quantum hardware.</p>
<div>{_md_html(body)}</div>{('<h2>Sources</h2><ul>' + srcs + '</ul>') if srcs else ''}{('<h2>Computed checks</h2><ul>' + chk + '</ul>') if chk else ''}"""
