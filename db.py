"""SQLite persistence: accounts, sessions, settings, token usage, saved conversations. Passwords use PBKDF2-SHA256 (260k rounds) with a per-user salt."""
import sqlite3, os, hashlib, secrets, json, time, threading, re
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", "app.db"); os.makedirs(os.path.dirname(PATH), exist_ok=True)
_L = threading.Lock()
def _c():
    c = sqlite3.connect(PATH, timeout=30); c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA busy_timeout=30000'); c.row_factory = sqlite3.Row; return c
def init():
    with _L, _c() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE, name TEXT, salt TEXT, pw TEXT, created REAL, settings TEXT DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER, created REAL);
        CREATE TABLE IF NOT EXISTS usage(owner TEXT, day TEXT, tin INTEGER DEFAULT 0, tout INTEGER DEFAULT 0, calls INTEGER DEFAULT 0, runs INTEGER DEFAULT 0, PRIMARY KEY(owner, day));
        CREATE TABLE IF NOT EXISTS provider_consents(owner TEXT PRIMARY KEY, allow_hosted INTEGER NOT NULL, updated REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS convs(id TEXT PRIMARY KEY, owner TEXT, title TEXT, data TEXT, updated REAL);
        CREATE INDEX IF NOT EXISTS convs_owner ON convs(owner, updated);""")
init()
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,200}\.[^@\s]{2,}$")
def provider_consent(owner):
    with _c() as c: row = c.execute("SELECT allow_hosted FROM provider_consents WHERE owner=?", (owner,)).fetchone()
    return "remote" if row and row[0] else "local" if row else "unset"
def set_provider_consent(owner, allow_hosted):
    with _L, _c() as c:
        c.execute("INSERT INTO provider_consents VALUES(?,?,?) ON CONFLICT(owner) DO UPDATE SET allow_hosted=excluded.allow_hosted, updated=excluded.updated", (owner, int(bool(allow_hosted)), time.time()))
def _hash(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 260000, 32).hex()
def signup(email, name, pw):
    email = (email or "").strip().lower()
    if not EMAIL.match(email): raise ValueError("Enter a valid email address.")
    if len(pw or "") < 8: raise ValueError("Password must be at least 8 characters.")
    salt = secrets.token_hex(16)
    try:
        with _L, _c() as c:
            cur = c.execute("INSERT INTO users(email,name,salt,pw,created) VALUES(?,?,?,?,?)", (email, (name or email.split("@")[0])[:60], salt, _hash(pw, salt), time.time())); return cur.lastrowid
    except sqlite3.IntegrityError: raise ValueError("An account with this email already exists.")
def login(email, pw):
    with _c() as c: u = c.execute("SELECT * FROM users WHERE email=?", ((email or "").strip().lower(),)).fetchone()
    ok = u and secrets.compare_digest(_hash(pw or "", u["salt"]), u["pw"])
    if not ok: raise ValueError("Wrong email or password.")
    return u["id"]
def new_session(uid):
    t = secrets.token_urlsafe(32)
    with _L, _c() as c: c.execute("INSERT INTO sessions VALUES(?,?,?)", (t, uid, time.time()))
    return t
def end_session(t):
    with _L, _c() as c: c.execute("DELETE FROM sessions WHERE token=?", (t,))
def user_for(token):
    if not token: return None
    with _c() as c:
        r = c.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.created>?", (token, time.time() - 30 * 86400)).fetchone()
    return dict(r) if r else None
def public(u): return dict(id=u["id"], email=u["email"], name=u["name"], created=u["created"], settings=json.loads(u["settings"] or "{}"))
def update_user(uid, name=None, settings=None, pw=None, old=None):
    with _L, _c() as c:
        u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if name is not None: c.execute("UPDATE users SET name=? WHERE id=?", (name.strip()[:60] or u["name"], uid))
        if settings is not None:
            s = json.loads(u["settings"] or "{}"); s.update({k: v for k, v in settings.items() if k in ("theme", "speed", "mode", "voice_lang", "sources_per_answer") and isinstance(v, (str, int))}); c.execute("UPDATE users SET settings=? WHERE id=?", (json.dumps(s), uid))
        if pw:
            if not secrets.compare_digest(_hash(old or "", u["salt"]), u["pw"]): raise ValueError("Current password is wrong.")
            if len(pw) < 8: raise ValueError("New password must be at least 8 characters.")
            salt = secrets.token_hex(16); c.execute("UPDATE users SET salt=?, pw=? WHERE id=?", (salt, _hash(pw, salt), uid))
# ---- usage ----
def add_usage(owner, tin=0, tout=0, calls=1, runs=0):
    if not owner: return
    d = time.strftime("%Y-%m-%d")
    with _L, _c() as c:
        c.execute("INSERT OR IGNORE INTO usage(owner,day) VALUES(?,?)", (owner, d))
        c.execute("UPDATE usage SET tin=tin+?, tout=tout+?, calls=calls+?, runs=runs+? WHERE owner=? AND day=?", (tin, tout, calls, runs, owner, d))
def usage(owner, days=14):
    with _c() as c: rows = [dict(r) for r in c.execute("SELECT * FROM usage WHERE owner=? ORDER BY day DESC LIMIT ?", (owner, days))]
    today = time.strftime("%Y-%m-%d"); t = next((r for r in rows if r["day"] == today), dict(tin=0, tout=0, calls=0, runs=0))
    return dict(today=dict(tokens=t["tin"] + t["tout"], tin=t["tin"], tout=t["tout"], calls=t["calls"], runs=t["runs"]), days=[dict(day=r["day"], tokens=r["tin"] + r["tout"], runs=r["runs"]) for r in reversed(rows)], total_tokens=sum(r["tin"] + r["tout"] for r in rows))
# ---- conversations ----
def save_conv(owner, cid, title, data):
    with _L, _c() as c:
        c.execute("INSERT INTO convs VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=excluded.title, data=excluded.data, updated=excluded.updated WHERE owner=excluded.owner", (cid, owner, title[:90], json.dumps(data)[:900000], time.time()))
def list_convs(owner, limit=40):
    with _c() as c: return [dict(r) for r in c.execute("SELECT id,title,updated FROM convs WHERE owner=? ORDER BY updated DESC LIMIT ?", (owner, limit))]
def get_conv(owner, cid):
    with _c() as c: r = c.execute("SELECT * FROM convs WHERE id=? AND owner=?", (cid, owner)).fetchone()
    return dict(id=r["id"], title=r["title"], data=json.loads(r["data"])) if r else None
def del_conv(owner, cid):
    with _L, _c() as c: c.execute("DELETE FROM convs WHERE id=? AND owner=?", (cid, owner))

def rename_conv(owner, cid, title):
    with _L, _c() as c: c.execute("UPDATE convs SET title=? WHERE id=? AND owner=?", (title.strip()[:80] or "Untitled", cid, owner))
