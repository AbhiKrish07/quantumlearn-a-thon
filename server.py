"""uvicorn server:app --port 8000   (open http://localhost:8000)"""
import json, os, re, uuid, queue, threading, glob, io
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional
from agent import run, _json
from circuit_agent import run_circuit_agent, to_qasm
from llm import Router
import sim, experiments, backends
from reproduce import run_reproduce
import optimizer, store, tasks, concepts, db, llm

import time, logging, collections, hmac, secrets
from fastapi import Request
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s"); log = logging.getLogger("qra")
app = FastAPI(); router = Router(); HERE = os.path.dirname(os.path.abspath(__file__)); DOCS = {}

# ---- production guard rails -------------------------------------------------------------
ACCESS_KEY = os.getenv("QRA_ACCESS_KEY", "")                 # optional: require X-Access-Key (or ?key=) on /api/*
RATE = int(os.getenv("QRA_RATE_PER_MIN", "40")); HEAVY = int(os.getenv("QRA_HEAVY_PER_MIN", "10")); MAX_Q = 2000
MAX_UPLOAD = int(os.getenv("QRA_MAX_UPLOAD_MB", "10")) * 1024 * 1024
_hits = collections.defaultdict(collections.deque); _sem = threading.BoundedSemaphore(int(os.getenv("QRA_MAX_CONCURRENT_RUNS", "6")))
HEAVY_PATHS = ("/api/transcribe", "/api/chat", "/api/task", "/api/reproduce", "/api/hardware/run", "/api/review", "/api/lab/run")
def _limited(ip, bucket, limit):
    now = time.time(); d = _hits[(ip, bucket)]
    while d and now - d[0] > 60: d.popleft()
    if len(d) >= limit: return True
    d.append(now); return False
@app.middleware("http")
async def guard(request: Request, call_next):
    p = request.url.path; ip = request.client.host if request.client else "?"; t0 = time.time()
    u = db.user_for(request.cookies.get("qr_session")); gid = request.cookies.get("qr_guest"); new_guest = None
    if not gid: gid = new_guest = secrets.token_urlsafe(12)
    request.state.user = u; request.state.owner = f"u:{u['id']}" if u else f"g:{gid}"
    if p.startswith("/api/") and p != "/api/health":
        if ACCESS_KEY and not hmac.compare_digest(request.headers.get("x-access-key", request.query_params.get("key", "")), ACCESS_KEY):
            return JSONResponse({"error": "access key required"}, 401)
        if _limited(ip, "all", RATE) or (p in HEAVY_PATHS and _limited(ip, "heavy", HEAVY)): return JSONResponse({"error": "rate limit: slow down and retry in a minute"}, 429, headers={"Retry-After": "30"})
        q = request.query_params.get("q") or request.query_params.get("target") or ""
        if len(q) > MAX_Q: return JSONResponse({"error": f"input too long (max {MAX_Q} characters)"}, 413)
    resp = await call_next(request)
    if new_guest: resp.set_cookie("qr_guest", new_guest, max_age=365 * 86400, httponly=True, samesite="lax")
    if p.startswith("/static/") or p in ("/", "/app", "/classic"): resp.headers["Cache-Control"] = "no-cache"      # always revalidate: edits show up without a hard refresh
    resp.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "SAMEORIGIN", "Referrer-Policy": "no-referrer", "Content-Security-Policy": "default-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net https://unpkg.com https://cdnjs.cloudflare.com data:; img-src 'self' data:"})
    if p.startswith("/api/"): log.info("%s %s %s %s %.2fs", ip, request.method, p, resp.status_code, time.time() - t0)
    return resp

LIMIT_USER = int(os.getenv("QRA_DAILY_TOKENS_USER", "400000")); LIMIT_GUEST = int(os.getenv("QRA_DAILY_TOKENS_GUEST", "80000"))
def limit_for(request): return LIMIT_USER if request.state.user else LIMIT_GUEST
def me_payload(request):
    o = request.state.owner; u = request.state.user; use = db.usage(o)
    return dict(user=db.public(u) if u else None, owner_kind="user" if u else "guest", usage=use, limit=limit_for(request))
def _auth_ok(request, bucket):
    ip = request.client.host if request.client else "?"; return not _limited(ip, bucket, 10)
class AuthReq(BaseModel):
    email: str; password: str; name: str = ""
@app.post("/api/auth/signup")
def auth_signup(r: AuthReq, request: Request):
    if not _auth_ok(request, "auth"): return JSONResponse({"error": "Too many attempts. Wait a minute."}, 429)
    try: uid = db.signup(r.email, r.name, r.password)
    except ValueError as e: return JSONResponse({"error": str(e)}, 400)
    resp = JSONResponse({"ok": True}); resp.set_cookie("qr_session", db.new_session(uid), max_age=30 * 86400, httponly=True, samesite="lax"); return resp
@app.post("/api/auth/login")
def auth_login(r: AuthReq, request: Request):
    if not _auth_ok(request, "auth"): return JSONResponse({"error": "Too many attempts. Wait a minute."}, 429)
    try: uid = db.login(r.email, r.password)
    except ValueError as e: return JSONResponse({"error": str(e)}, 401)
    resp = JSONResponse({"ok": True}); resp.set_cookie("qr_session", db.new_session(uid), max_age=30 * 86400, httponly=True, samesite="lax"); return resp
@app.post("/api/auth/logout")
def auth_logout(request: Request):
    db.end_session(request.cookies.get("qr_session")); resp = JSONResponse({"ok": True}); resp.delete_cookie("qr_session"); return resp
@app.get("/api/me")
def me(request: Request): return me_payload(request)
class MeReq(BaseModel):
    name: Optional[str] = None; settings: Optional[dict] = None; password: Optional[str] = None; old_password: Optional[str] = None
@app.patch("/api/me")
def me_update(r: MeReq, request: Request):
    u = request.state.user
    if not u: return JSONResponse({"error": "Sign in to change your profile."}, 401)
    try: db.update_user(u["id"], r.name, r.settings, r.password, r.old_password)
    except ValueError as e: return JSONResponse({"error": str(e)}, 400)
    request.state.user = db.user_for(request.cookies.get("qr_session")); return me_payload(request)
class ConvReq(BaseModel):
    title: str = "Untitled"; data: dict = {}
@app.get("/api/conversations")
def conv_list(request: Request): return db.list_convs(request.state.owner)
@app.put("/api/conversations/{cid}")
def conv_put(cid: str, r: ConvReq, request: Request):
    db.save_conv(request.state.owner, re.sub(r"\W", "", cid)[:40], r.title, r.data); return dict(ok=True)
@app.get("/api/conversations/{cid}")
def conv_get(cid: str, request: Request): return db.get_conv(request.state.owner, re.sub(r"\W", "", cid)[:40]) or JSONResponse({"error": "not found"}, 404)
class RenameReq(BaseModel):
    title: str
@app.patch("/api/conversations/{cid}")
def conv_rename(cid: str, r: RenameReq, request: Request): db.rename_conv(request.state.owner, re.sub(r"\W", "", cid)[:40], r.title); return dict(ok=True)
@app.delete("/api/conversations/{cid}")
def conv_del(cid: str, request: Request): db.del_conv(request.state.owner, re.sub(r"\W", "", cid)[:40]); return dict(ok=True)

import hashlib
REPLAY = os.path.join(HERE, ".cache", "replay"); os.makedirs(REPLAY, exist_ok=True); REPLAY_TTL = int(os.getenv("QRA_REPLAY_DAYS", "7")) * 86400
def replay_key(kind, mode, q): return hashlib.sha1(f"{kind}|{mode or ''}|{re.sub(chr(92)+'s+', ' ', q.lower().strip())}".encode()).hexdigest()[:20]
def replay_load(k):
    p = os.path.join(REPLAY, k + ".json")
    if not os.path.exists(p) or time.time() - os.path.getmtime(p) > REPLAY_TTL: return None
    try:
        ev = json.load(open(p)); fin = next(e for e in ev if e.get("step") == "final")
        fin["cached"] = True; fin["cached_at"] = int(os.path.getmtime(p)); return ev
    except Exception: return None
def replay_save(k, ev):
    try: json.dump(ev, open(os.path.join(REPLAY, k + ".json"), "w"))
    except Exception: pass
@app.get("/api/health")
def health():
    ready = router.status() if hasattr(router, "status") else {}
    return dict(ok=True, engines_ready=bool(ready.get("ready", True)), runs_saved=len(store.listing(500)), guard=dict(access_key=bool(ACCESS_KEY), rate_per_min=RATE))

HIDE = {"model", "models"}
def clean(o):
    """Never leak which models are used."""
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items() if k not in HIDE}
    if isinstance(o, list): return [clean(x) for x in o]
    return o

def _persist(e, label):
    """Save finished runs to the library so they can be compared and exported."""
    try:
        if e.get("step") == "final" and not e.get("offtopic") and not e.get("conversational") and (e.get("answer") or e.get("circuit")):
            kind = "research" if e.get("answer") and not e.get("circuit") else "circuit"
            e["run_id"] = store.save(kind, (label or "run")[:70], {k: v for k, v in e.items() if k not in ("t",)})
    except Exception: pass

def sse(gen, label=None):
    def g():
        for e in gen:
            _persist(e, label); yield f"data: {json.dumps(clean(e), default=str)}\n\n"
        yield "event: done\ndata: {}\n\n"
    return StreamingResponse(g(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

def stream_fn(fn, *a, owner=None):
    if not _sem.acquire(blocking=False): yield dict(agent="orchestrator", step="error", error="server busy: too many runs in progress, retry shortly", t=0); return
    try: yield from _stream_fn(fn, *a, owner=owner)
    finally: _sem.release()

def _stream_fn(fn, *a, owner=None):
    q = queue.Queue(); t = {"t": __import__("time").time()}
    def emit(**e): e["t"] = round(__import__("time").time() - t["t"], 1); q.put(e)
    def work():
        llm.OWNER.set(owner)
        try: fn(*a, emit)
        except Exception as e: emit(agent="orchestrator", step="error", error=f"{type(e).__name__}: {e}")
        q.put(None)
    threading.Thread(target=work, daemon=True).start()
    while (e := q.get()) is not None: yield e

CIRCUIT_WORDS = re.compile(r"\b(circuit|gate|qubit|ghz|bell state|grover|qft|fourier transform|simulate|create a|build a|generate a|swap|cnot|hadamard|entangle)", re.I)
RESEARCH_WORDS = re.compile(r"\b(papers?|literature|survey|cite|citations?|sources?|research|derive|derivation|prove|proof|compare|versus|review|state of the art|reproduce|simulation|experiment|demonstrate)\b", re.I)
QUANTUM = re.compile(r"quantum|qubit|qutrit|circuit|gate|hadamard|cnot|entangl|superposition|bloch|hilbert|unitary|hamiltonian|eigen|vqe|qaoa|vqc|grover|shor|qft|fourier|teleport|decoheren|noise|nisq|error.correct|stabiliz|surface code|barren|variational|ansatz|amplitude|measurement|qiskit|cirq|pennylane|annealing|bell|ghz|spin|wavefunction|schr[oö]dinger|pauli|density matrix|fidelity|oracle|phase estimation|trotter|lindblad|clifford|toffoli|simulat", re.I)
FOLLOW = re.compile(r"\b(it|that|this|those|these|they|them|why|how|what about|and|more|explain|again|simpler|example|prove)\b", re.I)

SCOPE_SYS = """Classify the user's message. Reply with exactly one word:
QUANTUM - about quantum computing/information/physics or the maths, algorithms, hardware, error mitigation or software behind them (parameter-shift, ansatz, trainability, transpilation, routing...).
SMALLTALK - greeting, thanks, who are you, what can you do, chit-chat.
GENERAL - any other ordinary question or request (science, coding, writing, advice, facts).
UNSAFE - asks for help seriously harming people."""
SMALL = re.compile(r"^\s*(hi+|hello+|hey+|yo|sup|hola|good (morning|afternoon|evening)|thanks?( you)?|thx|ok(ay)?|cool|nice|great|bye|who are you|what are you|what can you do|help|how are you.*)\W*$", re.I)
_scope_cache = {}
def classify(q, history):
    if SMALL.match(q): return "smalltalk"
    if QUANTUM.search(q): return "quantum"
    if history and len(q) < 160 and FOLLOW.search(q): return "quantum"
    k = q.strip().lower()[:300]
    if k in _scope_cache: return _scope_cache[k]
    try:
        _, a = router.call("router", SCOPE_SYS, q[:400], max_tokens=4, temperature=0, fast=True); w = a.strip().upper()
        r = "quantum" if w.startswith("QUANTUM") else "smalltalk" if w.startswith("SMALL") else "unsafe" if w.startswith("UNSAFE") else "general"
    except Exception: r = "general"
    _scope_cache[k] = r; return r
def in_scope(q, history): return classify(q, history) == "quantum"

BUILD = re.compile(r"^\s*(please\s+|can you\s+|could you\s+)?(create|build|generate|make|simulate|design|implement|construct|prepare|run)\b|\b(circuit|gates?)\s+(for|that|to|which)\b", re.I)
def intent(q, history=()):
    c = classify(q, history)
    if c != "quantum": return {"smalltalk": "smalltalk", "general": "general", "unsafe": "offtopic"}[c]
    r = bool(RESEARCH_WORDS.search(q))
    return "chat"      # conversation by default: agents (research, simulate, review...) run only when the user types a slash command or switches Agent mode on

PERSONA = """You are Qubit, the assistant inside Qubit Research, a tool built for quantum computing research: finding and checking papers, explaining the maths, building and simulating circuits, and reproducing paper claims by simulation. Be warm, natural and direct, like a sharp colleague. Match the user's tone and length; no filler, no emojis, no headings for short answers."""
SMALL_SYS = PERSONA + """\nThe user is greeting you or making small talk. Reply in 1-3 friendly sentences. If it is a greeting or 'what can you do', mention in one line what you are best at and offer two concrete things to try (for example: 'explain why barren plateaus happen' or 'build a 3-qubit GHZ circuit and simulate it')."""
GENERAL_SYS = PERSONA + """\nThe user asked something outside quantum computing. Answer it helpfully and accurately in a short, natural way (under about 150 words unless they ask for more). If WEB RESULTS are provided, base factual claims on them and cite as [n]; if they conflict or do not answer, say so. Never invent facts, links or citations. End with one short line, varied each time, noting that you are specialised in quantum computing so answers there come with sources and simulations, and invite a quantum question if it fits."""
CHAT_SYS = PERSONA + """\nYou are in tutor mode. Answer questions about quantum computing, quantum information and closely related physics/maths.
Be concise and exact. Use LaTeX ($..$, $$..$$) for maths. Give intuition first, then the formula. If a step is non-obvious, derive it briefly.
Talk naturally, like a colleague. You have no web access in this mode: never cite specific papers, authors, years or numbers from memory. If the user needs sources or numerical evidence, end with one line telling them to use 'Research with sources' or 'Run experiment'.
If the question is ambiguous, state your assumption in one line."""
STANDALONE_SYS = "Rewrite the user's last message as ONE standalone quantum-computing question or request, resolving pronouns using the history. Output only the rewritten text, nothing else."
OFFTOPIC = "I cannot help with that one. I am happy to help with quantum computing questions, general questions, or building and simulating circuits."

CHAT_WEB_SYS = PERSONA + """\nYou are chatting with a researcher. Talk like a knowledgeable colleague: short, direct, natural, no headings or report structure. Use LaTeX ($..$) for maths.
WEB RESULTS may be provided: use them for anything about specific papers, authors or numbers, cite them as [n], and never cite a paper, author, year or number that is not in them, and only use [n] tags that appear in WEB RESULTS, never reference numbers you remember. If you do not know, say so.
If they would clearly benefit from a full sourced study with checked citations, say once at the end that /research <question> does that; if they want a circuit built and run, /simulate."""
def converse(q, hist, mode, *rest):
    emit = rest[-1]; system = rest[0] if len(rest) > 1 else None; web = []
    if system is GENERAL_SYS or system == "web" or system == "qweb":
        system = CHAT_WEB_SYS if system == "qweb" else GENERAL_SYS
        try:
            import websearch; web = websearch.research_web(q, 5, 2)
            emit(agent="web", step="search", n=len(web))
        except Exception: web = []
    ctxt = "\n".join(f"USER: {h['u']}\nASSISTANT: {h['a']}" for h in hist[-3:])
    prompt = (f"CONVERSATION SO FAR:\n{ctxt}\n\n" if ctxt else "") + (("WEB RESULTS:\n" + "\n".join(f"[{w['n']}] {w['title']} ({w['url']}): {w['snippet']} {w['text'][:900]}" for w in web) + "\n\n") if web else "") + f"USER: {q}"
    ans, buf = "", ""
    for p, ch in router.stream("writer", system or CHAT_SYS, prompt, fast=True, max_tokens=800):
        ans += ch; buf += ch
        if len(buf) >= 30 or p is None: emit(agent="tutor", step="token", text=buf); buf = ""
    if buf: emit(agent="tutor", step="token", text=buf)
    sug = []
    if system is not CHAT_SYS and system is not None and system is SMALL_SYS: sug = ["Explain why barren plateaus happen", "Build a 3-qubit GHZ circuit and simulate it", "How does Grover search work?"]
    elif ans and len(ans) > 60:
        from agent import takeaway
        _, sug = takeaway(router, q, ans)
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", ans)})
    srcs = [dict(n=w["n"], title=w["title"], url=w["url"], authors=[], year=None) for w in web if w["n"] in cited]
    emit(agent="orchestrator", step="final", answer=ans, suggestions=sug, verified=None, conversational=True, web=bool(web), sources=srcs, experiments=[])

def standalone(q, hist):
    if not hist or not (len(q) < 90 or FOLLOW.search(q[:40])): return q
    try:
        ctxt = "\n".join(f"USER: {h['u']}\nASSISTANT: {h['a'][:300]}" for h in hist[-2:])
        _, out = router.call("structured", STANDALONE_SYS, f"HISTORY:\n{ctxt}\n\nLAST MESSAGE: {q}", fast=True, max_tokens=120, temperature=0)
        out = out.strip().strip('"')
        return out if 8 < len(out) < 400 else q
    except Exception: return q

@app.get("/api/providers")
def providers():
    ok = lambda names: any(m["ok"] for ch in router.status().values() for m in ch if m["model"].split(":")[0] in names)
    return dict(ready=ok({"gemini", "groq", "ollama", "mlx"}), cloud=ok({"gemini", "groq"}), local=ok({"ollama", "mlx"}))

STT_HINT = "Quantum computing terms: qubit, Hadamard, CNOT, Grover, VQE, QAOA, barren plateau, parameter-shift, GHZ state, Bloch sphere, decoherence, transpiler, SWAP, Pauli, ansatz."
@app.post("/api/transcribe")
async def transcribe(audio: UploadFile = File(...)):
    """Speech to text with a hosted Whisper model (far more accurate than browser dictation on technical terms)."""
    key = os.getenv("GROQ_API_KEY")
    if not key: return JSONResponse({"error": "speech-to-text is not configured"}, 503)
    raw = await audio.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024: return JSONResponse({"error": "recording too long (max about 8 MB)"}, 413)
    if len(raw) < 800: return JSONResponse({"error": "recording was empty"}, 400)
    import httpx
    try:
        r = httpx.post("https://api.groq.com/openai/v1/audio/transcriptions", headers={"Authorization": "Bearer " + key}, timeout=40,
                       files={"file": (audio.filename or "speech.webm", raw, audio.content_type or "audio/webm")},
                       data={"model": "whisper-large-v3-turbo", "language": "en", "temperature": "0", "prompt": STT_HINT, "response_format": "json"})
        if r.status_code != 200: return JSONResponse({"error": f"transcription failed ({r.status_code})"}, 502)
        return dict(text=(r.json().get("text") or "").strip())
    except Exception as e: return JSONResponse({"error": f"transcription failed: {type(e).__name__}"}, 502)

from starlette.concurrency import run_in_threadpool
import review, lab, tools, tempfile
from fastapi.responses import FileResponse
@app.get("/api/review/libraries")
def review_libs(): return dict(libraries=review.libraries(), samples=list(review.SAMPLES))
@app.post("/api/review")
async def review_run(paper: Optional[UploadFile] = File(None), library: str = Form("arxiv"), sample: str = Form(""), rows: str = Form("")):
    try:
        if sample:
            if sample not in review.SAMPLES: return JSONResponse({"error": "unknown sample"}, 400)
            return await run_in_threadpool(review.run, review.SAMPLES[sample], library, None, json.loads(rows) if rows else None)
        if paper is None: return JSONResponse({"error": "attach a paper (.pdf, .txt or .md)"}, 400)
        name = paper.filename or "paper.txt"; ext = os.path.splitext(name)[1].lower()
        if ext not in (".pdf", ".txt", ".md"): return JSONResponse({"error": "unsupported file type: use .pdf, .txt or .md"}, 415)
        raw = await paper.read(MAX_UPLOAD + 1)
        if len(raw) > MAX_UPLOAD: return JSONResponse({"error": f"file too large (max {MAX_UPLOAD // 1048576} MB)"}, 413)
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as fh: fh.write(raw); tmp = fh.name
        try: return await run_in_threadpool(review.run, tmp, library, None, json.loads(rows) if rows else None)
        finally: os.unlink(tmp)
    except ValueError as e: return JSONResponse({"error": str(e)}, 400)
    except Exception as e: return JSONResponse({"error": f"Could not review this paper: {type(e).__name__}: {str(e)[:160]}"}, 400)
@app.get("/api/review/{rid}/paper.pdf")
async def review_pdf(rid: str):
    try: p = await run_in_threadpool(review.revised_pdf, rid)
    except FileNotFoundError: return JSONResponse({"error": "not found"}, 404)
    except Exception as e: return JSONResponse({"error": f"Could not build the revised paper: {type(e).__name__}"}, 500)
    return FileResponse(p, media_type="application/pdf", filename="revised-paper.pdf")
@app.get("/api/review/{rid}/review.html")
def review_html(rid: str):
    try: return FileResponse(review.review_html(rid), media_type="text/html")
    except FileNotFoundError: return JSONResponse({"error": "not found"}, 404)
class LabReq(BaseModel):
    circuit: dict; shots: int = 2048; noise: float = 0.01; seed: int = 17; title: str = "Circuit"
@app.post("/api/lab/run")
async def lab_run(r: LabReq):
    errs = sim.validate(r.circuit)
    if errs: return JSONResponse({"errors": errs}, 400)
    if r.circuit["n"] > 8: return JSONResponse({"error": "The Qiskit lab supports up to 8 qubits."}, 400)
    try: return await run_in_threadpool(lab.run_circuit, r.circuit, max(1, min(r.shots, 20000)), max(0.0, min(r.noise, 0.5)), r.seed, r.title)
    except ValueError as e: return JSONResponse({"error": str(e)}, 400)
    except Exception as e: return JSONResponse({"error": f"Lab run failed: {type(e).__name__}: {str(e)[:160]}"}, 500)

@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    raw = await file.read(MAX_UPLOAD + 1); name = file.filename or "file"
    if len(raw) > MAX_UPLOAD: return JSONResponse({"error": f"file too large (max {MAX_UPLOAD // 1048576} MB)"}, 413)
    if not name.lower().endswith((".pdf", ".txt", ".md", ".tex")): return JSONResponse({"error": "unsupported file type"}, 415)
    if name.lower().endswith(".pdf"):
        from pypdf import PdfReader
        text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(raw)).pages)
    else: text = raw.decode("utf-8", "ignore")
    if not text.strip(): return JSONResponse({"error": "no text could be extracted"}, 400)
    while len(DOCS) >= 50: DOCS.pop(next(iter(DOCS)))
    i = uuid.uuid4().hex[:8]; DOCS[i] = dict(name=name, text=text[:200000]); return dict(id=i, name=name, chars=len(text))

def review_chat(docs):
    """Skill: the chat agent reviews an attached paper with the rule-based claim ledger (no model decides a verdict)."""
    if not docs: yield dict(agent="orchestrator", step="error", error="Attach a paper (.pdf, .txt or .md) first, then ask me to review it.", t=0); return
    d = docs[0]; yield dict(agent="reviewer", step="start", title=d["name"], t=0)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh: fh.write(d["text"]); tmp = fh.name
    try: r = review.run(tmp, "arxiv")
    except Exception as e: yield dict(agent="orchestrator", step="error", error=f"Could not review this paper: {type(e).__name__}: {str(e)[:120]}", t=0); return
    finally: os.unlink(tmp)
    c = r["counts"]; yield dict(agent="reviewer", step="ledger", title=f"{r['coverage']['claims']} claims checked", t=1)
    bad = [f for f in r["findings"] if f["verdict"] in ("contradicted", "partially_supported", "unverifiable", "needs_source") or f["integrity"] in ("misused", "not_found")]
    L = [f"I checked **{r['coverage']['claims']} claims** in *{d['name']}* against {r['library_name']}.", "",
         f"Supported {c['supported']} · partly supported {c['partially_supported']} · contradicted {c['contradicted']} · unverifiable {c['unverifiable']} · needs source {c['needs_source']}.", ""]
    for f in bad[:8]:
        lab_ = {"misused": "Citation misused", "not_found": "Reference not found"}.get(f["integrity"]) if f["verdict"] == "supported" else None
        L.append(f"- **{lab_ or f['verdict'].replace('_', ' ').capitalize()}** (p.{f['page']}): {f['text'][:200]}" + (f"  \n  {f['reason']}." if f["reason"] else "") + (f" Fix: {f['fix']}" if f["fix"] and not f["fix"].startswith("No change") else ""))
    if len(bad) > 8: L.append(f"- …and {len(bad) - 8} more in the full review.")
    L += ["", "Every verdict comes from fixed rules and quotes the source, so you can verify it by hand. Open the full review or the revised paper below."]
    yield dict(agent="orchestrator", step="final", answer="\n".join(L), conversational=True, verified=None, sources=[], experiments=[], review=dict(id=r["report_id"], counts=c), t=2,
               suggestions=["Show the revised paper", "Which claims need a source?", "Review against the demo library"])
@app.get("/api/chat")
def chat(request: Request, q: str, mode: Optional[str] = None, docs: str = "", force: Optional[str] = None, h: str = "[]", agent: int = 0):
    owner = request.state.owner; llm.OWNER.set(owner); over = db.usage(owner)["today"]["tokens"] >= limit_for(request)
    try: hist = [x for x in json.loads(h)[-4:] if isinstance(x, dict) and "u" in x and "a" in x]
    except Exception: hist = []
    REVIEW_ASK = re.compile(r"\b(review|fact.?check|verify|audit)\b|\bclaims?\b|\bcheck (my|this|the) (paper|draft)", re.I)
    if force == "agent": force = ""; agent = True
    kind = force or ("review" if (docs and REVIEW_ASK.search(q)) else intent(q, hist))
    if agent and kind == "chat" and not force and BUILD.search(q) and not re.search(r"\b(papers?|literature|survey|cite)\b", q, re.I): kind = "circuit"
    if agent and kind == "chat" and not force: kind = "research"   # Agent mode: concept questions get a sourced research run
    def live():
        yield dict(agent="router", step="intent", intent=kind, t=0)
        if over: yield dict(agent="orchestrator", step="error", error="You have used today's token allowance. It resets tomorrow; sign in for a larger allowance.", t=0); return
        if kind not in ("smalltalk",): db.add_usage(owner, 0, 0, 0, 1)
        if kind == "offtopic": yield dict(agent="orchestrator", step="final", answer=OFFTOPIC, verified=None, conversational=True, offtopic=True, sources=[], experiments=[], t=0); return
        qq = q if kind == "chat" else standalone(q, hist)
        if qq != q: yield dict(agent="context", step="rewrite", standalone=qq, t=0)
        if kind == "task": yield from stream_fn(tasks.run_task, qq, router, owner=owner)
        elif kind == "smalltalk": yield from stream_fn(converse, q, hist, mode, SMALL_SYS, owner=owner)
        elif kind == "general": yield from stream_fn(converse, q, hist, mode, GENERAL_SYS, owner=owner)
        elif kind == "chat": yield from stream_fn(converse, q, hist, mode, ("qweb" if (RESEARCH_WORDS.search(q) or tools.named_targets(q)) else None), owner=owner)
        elif kind == "review": yield from review_chat([DOCS[d] for d in docs.split(",") if d in DOCS])
        elif kind == "circuit":
            fin = None
            for e in stream_fn(run_circuit_agent, qq, router, owner=owner):
                if e.get("step") == "final": fin = e; continue          # hold the final event until the Qiskit lab pass is attached
                yield e
            if fin:
                c = fin.get("circuit")
                if c and c.get("n", 9) <= 8:
                    try:
                        yield dict(agent="lab", step="route", t=fin.get("t", 0))
                        fin["lab"] = lab.run_circuit(c, 1024, 0.01, 7, qq[:80])
                        w = lab.check_prompt(q, c)
                        if w: fin["consistency_warning"] = w
                    except Exception as ex: fin["lab_error"] = str(ex)[:160]
                yield fin
        else:
            for e in run(qq, router, mode, docs=[DOCS[d] for d in docs.split(",") if d in DOCS], owner=owner):
                if e.get("step") == "final" and e.get("lib_rows") and e.get("answer") and not e.get("no_sources"):
                    try:
                        yield dict(agent="reviewer", step="self_check", title="Checking my own answer against the papers I retrieved", t=e.get("t", 0))
                        rows, nfull = tools.enrich_rows_fulltext(e["lib_rows"], e["answer"])
                        e["self_review"] = review.self_review(e["answer"], rows)
                        if e["self_review"]: e["self_review"]["basis"] = dict(fulltext=nfull, total=len(rows))
                    except Exception as ex: e["self_review_error"] = str(ex)[:120]
                yield e
    ck = replay_key(kind, mode, q) if (h in ("", "[]") and not docs and kind in ("research", "circuit", "task")) else None
    def gen():
        if ck and not over:
            rec = replay_load(ck)
            if rec:
                for e in rec:
                    yield e; time.sleep(0.004 if e.get("step") == "token" else 0.12)
                return
        buf, ok = [], False
        for e in live():
            buf.append(e); ok = ok or e.get("step") == "final"; yield e
            if e.get("step") == "error": ok = False; break
        if ck and ok: replay_save(ck, buf)
    return sse(gen(), q)

class SimReq(BaseModel):
    circuit: dict; shots: int = 1024; noise: float = 0.0; readout: float = 0.0; transpile: bool = False; step: Optional[int] = None
@app.post("/api/simulate")
def simulate(r: SimReq):
    errs = sim.validate(r.circuit)
    if errs: return JSONResponse({"errors": errs}, 400)
    c = sim.transpile_linear(r.circuit) if r.transpile else r.circuit
    psi = sim.statevector(c, r.step); n = c["n"]
    return dict(circuit=c, counts=sim.run_shots(c, min(r.shots, 20000), r.noise, r.readout), probs={format(i, f"0{n}b"): float(abs(a) ** 2) for i, a in enumerate(psi) if abs(a) > 1e-4},
                amplitudes={format(i, f"0{n}b"): [float(a.real), float(a.imag)] for i, a in enumerate(psi) if abs(a) > 1e-4},
                bloch=sim.bloch(psi, n), entropy=sim.entropy_per_qubit(sim.bloch(psi, n)), stats=sim.stats(c), qasm=to_qasm(c))

@app.get("/api/experiments")
def exp_catalog(): return {k: dict(desc=v["desc"], params=v["params"]) for k, v in experiments.CATALOG.items()}

class ExpReq(BaseModel):
    kind: str; params: dict = {}
@app.post("/api/experiment")
def run_exp(r: ExpReq):
    try:
        res = experiments.run(r.kind, r.params); res["seed"] = res.get("seed", 1234); res["run_id"] = store.save("experiment", f"{r.kind} {json.dumps(res['params'])[:50]}", res); return res
    except Exception as e: return JSONResponse({"error": str(e)}, 400)

@app.get("/api/reproduce")
def reproduce(request: Request, target: str): return sse(stream_fn(run_reproduce, target, router, owner=request.state.owner), "Reproduce: " + target)

class HwReq(BaseModel):
    circuit: dict; backend: str = "emulated"; shots: int = 1024; confirm: bool = False
@app.get("/api/hardware")
def hw_list(): return backends.available()
@app.post("/api/hardware/run")
def hw_run(r: HwReq):
    errs = sim.validate(r.circuit)
    if errs: return JSONResponse({"errors": errs}, 400)
    if r.backend == "local": return backends.run_local(r.circuit, r.shots)
    if r.backend == "emulated": return backends.run_emulated(r.circuit, r.shots)
    if r.backend == "iqm":
        if not r.confirm: return JSONResponse({"error": "Real hardware submits your circuit to IQM Garnet through IQM Resonance under your account and uses your credits. Resend with confirm=true."}, 400)
        if not next(b for b in backends.available() if b["id"] == "iqm")["ok"]: return JSONResponse({"error": "IQM backend not configured (IQM_API_KEY and qiskit-iqm)."}, 400)
        try: return backends.submit_iqm(r.circuit, r.shots)
        except Exception as e: return JSONResponse({"error": f"{type(e).__name__}: {e}"}, 500)
    return JSONResponse({"error": "unknown backend"}, 400)
@app.get("/api/hardware/job/{jid}")
def hw_job(jid: str): return backends.job_status(jid)

@app.get("/api/task")
def task(request: Request, q: str): return sse(stream_fn(tasks.run_task, q, router, owner=request.state.owner), "Task: " + q)

class OptReq(BaseModel):
    circuit: Optional[dict] = None; demo: Optional[str] = None
@app.post("/api/optimize")
def optimize(r: OptReq):
    c = r.circuit or optimizer.demo_circuits().get(r.demo or "")
    if not c: return JSONResponse({"error": "give a circuit or a demo name", "demos": list(optimizer.demo_circuits())}, 400)
    errs = sim.validate(c)
    if errs: return JSONResponse({"errors": errs}, 400)
    res = optimizer.optimize(c); store.save("optimize", f"Optimize: CNOT {res['before']['cx']} to {res['after']['cx']}", res); return res
@app.get("/api/optimize/demos")
def opt_demos(): return {k: dict(circuit=v, cx=optimizer._cx(sim.lower(v))) for k, v in optimizer.demo_circuits().items()}

import tutorial
@app.get("/api/tutorials")
def tut_list(): return tutorial.catalog()
@app.get("/api/tutorial/{lid}")
def tut(lid: str): return tutorial.build(lid) if lid in tutorial.LESSONS else JSONResponse({"error": "unknown lesson"}, 404)

@app.get("/api/library")
def library(): return store.listing()
@app.get("/api/library/compare")
def lib_compare(ids: str): return clean(store.compare([i for i in ids.split(",") if i][:4]))
@app.get("/api/library/{rid}")
def lib_get(rid: str): return store.get(rid) or JSONResponse({"error": "not found"}, 404)
@app.post("/api/library/{rid}/share")
def lib_share(rid: str, request: Request):
    t = store.share(re.sub(r"[^\w\-]", "", rid))
    return {"token": t, "url": str(request.base_url).rstrip("/") + "/share/" + t} if t else JSONResponse({"error": "not found"}, 404)
@app.delete("/api/library/{rid}/share")
def lib_unshare(rid: str): store.unshare(re.sub(r"[^\w\-]", "", rid)); return dict(ok=True)
@app.get("/share/{token}")
def share_page(token: str):
    from fastapi.responses import HTMLResponse
    r = store.shared(re.sub(r"[^\w\-]", "", token))
    return HTMLResponse(store.share_html(r)) if r else HTMLResponse("<h3>This link is invalid or was removed.</h3>", 404)
@app.get("/api/library/{rid}/report.pdf")
def lib_pdf(rid: str):
    try: pdf = store.report_pdf(re.sub(r"[^\w\-]", "", rid))
    except Exception as e: return JSONResponse({"error": f"could not build PDF: {type(e).__name__}"}, 500)
    from fastapi.responses import Response
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="qubit-research-{rid}.pdf"'}) if pdf else JSONResponse({"error": "not found"}, 404)
@app.get("/api/library/{rid}/notebook")
def lib_nb(rid: str):
    nb = store.notebook(rid)
    return JSONResponse(nb, headers={"Content-Disposition": f'attachment; filename="qubit-research-{rid}.ipynb"'}) if nb else JSONResponse({"error": "not found"}, 404)

@app.get("/api/runs")
def runs():
    out = []
    for f in sorted(glob.glob(os.path.join(HERE, "runs", "*.json")), reverse=True)[:30]:
        try: j = json.load(open(f)); out.append(dict(id=os.path.basename(f)[:-5], question=j["question"]))
        except Exception: pass
    return out
@app.get("/api/runs/{rid}")
def get_run(rid: str):
    f = os.path.join(HERE, "runs", re.sub(r"\W", "", rid) + ".json")
    return clean(json.load(open(f))) if os.path.exists(f) else JSONResponse({"error": "not found"}, 404)

class ConceptReq(BaseModel):
    name: str; field: str = "General"; blurb: str = ""
class UnderReq(BaseModel):
    level: str
@app.get("/api/concepts")
def concepts_list(): return concepts.list_all()
@app.post("/api/concepts")
def concepts_add(r: ConceptReq): return dict(id=concepts.add(r.name.strip()[:80], r.field.strip()[:30] or "General", r.blurb[:400]))
@app.post("/api/concepts/{cid}/verify")
def concepts_verify(cid: str):
    st = concepts.verify(cid); return dict(source=st) if st else JSONResponse({"error": "unknown concept"}, 404)
@app.post("/api/concepts/{cid}/understanding")
def concepts_under(cid: str, r: UnderReq): concepts.set_understanding(cid, r.level); return dict(ok=True)
@app.get("/api/workspace")
def workspace():
    items = store.listing(500); research = [i for i in items if i["kind"] == "research"]
    papers = 0
    for i in research[:60]:
        d = store.get(i["id"]); papers += len((d or {}).get("payload", {}).get("sources", []))
    cs = concepts.list_all()
    return dict(concepts=len(cs), papers=papers, experiments=sum(i["kind"] in ("experiment", "optimize") for i in items), open_questions=sum(c["source"] != "verified" for c in cs), reports=len(research), runs=items[:40])

app.mount("/static", StaticFiles(directory=os.path.join(HERE, "ui")), name="static")
@app.get("/classic")
def classic(): return FileResponse(os.path.join(HERE, "ui", "classic.html"))
@app.get("/app")
def workspace_app():
    from fastapi.responses import HTMLResponse
    html = open(os.path.join(HERE, "ui", "index.html"), encoding="utf-8").read()
    for f in ("app.js", "viz3d.js", "sim.js", "app-theme.css"):   # version each asset by mtime so edits are never served stale
        html = html.replace(f'/static/{f}"', f'/static/{f}?v={int(os.path.getmtime(os.path.join(HERE, "ui", f)))}"')
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})
@app.get("/")
def index(): return FileResponse(os.path.join(HERE, "ui", "landing.html"))
