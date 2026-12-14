"""Pre-computes the demo questions through the running server so they replay instantly (about 0.5 s) during the demo.
Start the server, then: python3 bench/warm_demo.py   (add your own questions as arguments). Cached answers expire after QRA_REPLAY_DAYS (7)."""
import sys, json, time, urllib.parse, httpx
DEMO = [("Create a 3-qubit GHZ state optimized for linear hardware connectivity", "circuit"),
        ("How does circuit depth affect trainability of a variational circuit?", "research"),
        ("How does Grover search achieve a quadratic speedup?", "research"),
        ("Why do barren plateaus occur in variational quantum circuits?", "research")]
items = [(q, "research") for q in sys.argv[1:]] or DEMO
for q, force in items:
    t = time.time(); n = 0
    with httpx.stream("GET", "http://localhost:8000/api/chat?" + urllib.parse.urlencode({"q": q, "force": force}), timeout=240) as r:
        for line in r.iter_lines():
            if line.startswith("data:") and '"step": "final"' in line.replace('"step":"final"', '"step": "final"'): n += 1
    print(f"{round(time.time()-t,1):>6}s  final={n}  {q[:70]}", flush=True)
