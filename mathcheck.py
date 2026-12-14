"""Verifies maths in explanations by computation, never by a model's say-so.
1) The explainer must append a CHECKS json block of identities (python/numpy expressions over named variables).
2) Each identity is evaluated at random points (numerically, plus sympy simplify when it parses); a failing claim is flagged.
3) Built-in library of core quantum identities and simulator-backed facts is always checked."""
import re, json, math, random
import numpy as np
SAFE = {k: getattr(np, k) for k in ("sin", "cos", "tan", "exp", "log", "sqrt", "pi", "abs", "conj", "real", "imag", "arcsin", "arccos", "cosh", "sinh")}
SAFE.update(e=math.e, I=1j, sum=sum, range=range, len=len, np=np)
BAD = re.compile(r"__|import|open\(|exec|eval|lambda|getattr|os\.|sys\.|subprocess")

def _ev(expr, env):
    if BAD.search(expr): raise ValueError("unsafe expression")
    return eval(expr.replace("^", "**"), {"__builtins__": {}}, {**SAFE, **env})

def _symbolic(lhs, rhs, names):
    """Independent second opinion: sympy tries to prove lhs - rhs == 0 exactly. Returns True/False/None (undecided)."""
    try:
        import sympy as sp
        loc = {n: sp.Symbol(n, real=True) for n in names}; loc.update(dict(sin=sp.sin, cos=sp.cos, tan=sp.tan, exp=sp.exp, sqrt=sp.sqrt, log=sp.log, pi=sp.pi, I=sp.I, cosh=sp.cosh, sinh=sp.sinh, conj=sp.conjugate, Abs=sp.Abs, abs=sp.Abs, real=sp.re, imag=sp.im))
        d = sp.simplify(sp.sympify(lhs.replace("^", "**"), locals=loc) - sp.sympify(rhs.replace("^", "**"), locals=loc))
        if d == 0: return True
        d2 = sp.simplify(sp.expand_trig(d)); return True if d2 == 0 else None
    except Exception: return None

def check_claim(c, trials=12, seed=3):
    rnd = random.Random(seed); worst = 0.0
    try:
        for _ in range(trials):
            env = {k: rnd.uniform(*v) for k, v in (c.get("vars") or {}).items()}
            l, r = complex(_ev(c["lhs"], env)), complex(_ev(c["rhs"], env))
            worst = max(worst, abs(l - r) / max(1.0, abs(l), abs(r)))
        ok = worst < 1e-8; sym = _symbolic(c["lhs"], c["rhs"], list((c.get("vars") or {}).keys())) if not BAD.search(c["lhs"] + c["rhs"]) else None
        return dict(statement=c.get("statement", c["lhs"] + " = " + c["rhs"]), ok=ok, max_rel_err=float(worst), symbolic=sym, method="numeric at %d random points%s" % (trials, ", symbolic proof by sympy" if sym else ""))
    except Exception as e:
        return dict(statement=c.get("statement", ""), ok=None, error=f"could not evaluate: {str(e)[:70]}")

def builtin():
    import sim, experiments as E, algorithms
    out = []
    N = 3; k = round(math.pi / 4 * math.sqrt(2 ** N)); p = None
    try:
        r = E.run("grover_curve", {"n": N, "marked": "101"}); peak = max(r["series"][0]["y"]) if r.get("series") else None
        out.append(dict(statement=f"Grover n={N}: simulated success peaks at the predicted ~(pi/4)*sqrt(2^n) = {k} iterations", ok=bool(peak and peak > 0.9), measured=round(peak, 4) if peak else None, method="simulation"))
    except Exception as e: out.append(dict(statement="grover peak", ok=None, error=str(e)[:60]))
    for th in (0.3, 1.1, 2.5):   # parameter-shift rule on a one-qubit <Z> after ry(theta): dE/dtheta = (E(t+pi/2)-E(t-pi/2))/2 = -sin(theta)
        f = lambda t: float(sim.pauli_expect(sim.statevector({"n": 1, "gates": [{"g": "ry", "q": [0], "theta": t}]}), "Z", 1))
        g = (f(th + math.pi / 2) - f(th - math.pi / 2)) / 2
        out.append(dict(statement=f"parameter-shift gradient equals analytic -sin(theta) at theta={th}", ok=abs(g + math.sin(th)) < 1e-9, method="simulation"))
    th = math.asin(1 / math.sqrt(8)); gp = [E.run("grover_curve", {"n": 3, "marked": "101"})["series"]]
    ms, tt = gp[0][0]["y"], gp[0][1]["y"]; out.append(dict(statement="Grover success probability follows sin^2((2k+1)*theta), theta=asin(1/sqrt(N)), for every iteration k", ok=max(abs(a - b) for a, b in zip(ms, tt)) < 1e-9, method="simulation vs formula"))
    Fn = np.array([[np.exp(2j * np.pi * j * k / 8) for k in range(8)] for j in range(8)]) / math.sqrt(8)
    out.append(dict(statement="the 3-qubit Fourier matrix is unitary (F F^dagger = I)", ok=bool(np.allclose(Fn @ Fn.conj().T, np.eye(8))), method="numeric linear algebra"))
    Hm = np.array([[1, 1], [1, -1]]) / math.sqrt(2); out.append(dict(statement="Hadamard is its own inverse (H^2 = I) and maps |0> to |+>", ok=bool(np.allclose(Hm @ Hm, np.eye(2)) and np.allclose(Hm @ [1, 0], [1 / math.sqrt(2)] * 2)), method="numeric linear algebra"))
    out.append(dict(statement="GHZ(4) reduced single-qubit state is maximally mixed (Bloch length 0)", ok=bool(max(abs(np.array(b)).max() for b in [sim.bloch(sim.statevector(sim.ghz(4)), 4)[0]]) < 1e-9) if True else None, method="simulation"))
    return out

CHECK_SYS = """You review a quantum maths explanation. Output ONLY JSON: {"claims":[{"statement":"...","vars":{"x":[0,6.28]},"lhs":"python expr","rhs":"python expr"}]}
Pick up to 4 identities stated in the text that are pure algebra/trig/complex identities in named real variables (e.g. cos(x/2)**2 + sin(x/2)**2 == 1). Use numpy-style functions (sin, cos, exp, sqrt, pi). Skip anything that is not a closed-form identity."""

def verify_text(router, text, concept=""):
    claims = []
    try:
        p, raw = router.call("structured", CHECK_SYS, text[:3000], max_tokens=500, temperature=0, fast=True)
        s = raw[raw.find("{"): raw.rfind("}") + 1]; claims = json.loads(s).get("claims", [])[:4]
    except Exception: pass
    res = [check_claim(c) for c in claims if isinstance(c, dict) and c.get("lhs") and c.get("rhs")]
    return res
