"""Guided visual tutorials. Each step adds gates to a circuit; state, probabilities and Bloch vectors come from the simulator, so the numbers shown are real."""
import sim, algorithms
G = lambda g, *q, **k: dict(g=g, q=list(q), **k)
LESSONS = {
 "superposition": dict(title="Superposition", n=1, steps=[
   ("Start in |0>", "A qubit starts in the state |0>: measuring it always gives 0. The Bloch vector points up.", []),
   ("Apply a Hadamard", "H rotates the state onto the equator of the Bloch sphere. The amplitudes are now equal, so a measurement gives 0 or 1 with probability 1/2 each.", [G("h", 0)]),
   ("Apply Z (a phase flip)", "Z changes the sign of the |1> amplitude. Probabilities do not change, but the Bloch vector now points the other way along the equator. Phase is invisible to a single measurement but matters for interference.", [G("z", 0)]),
   ("Apply H again", "H on this state turns the phase difference into a probability difference: interference sends everything to |1>. This is the basic trick behind every quantum speed-up.", [G("h", 0)])]),
 "entanglement": dict(title="Entanglement (Bell state)", n=2, steps=[
   ("Two qubits in |00>", "Both qubits start at 0. Each has its own Bloch vector pointing up.", []),
   ("Hadamard on qubit 0", "Qubit 0 enters superposition. The pair is still a product state: qubit 1 is unaffected.", [G("h", 0)]),
   ("CNOT (control 0, target 1)", "CNOT flips qubit 1 when qubit 0 is 1. The result is (|00> + |11>)/sqrt(2): outcomes 00 and 11 each with probability 1/2, and never 01 or 10. Each qubit alone now looks maximally mixed (Bloch vector length 0), the signature of entanglement.", [G("cx", 0, 1)])]),
 "ghz": dict(title="GHZ state across 4 qubits", n=4, steps=[
   ("Four qubits in |0000>", "Start with all qubits at 0.", []),
   ("Hadamard on qubit 0", "Put the first qubit into superposition.", [G("h", 0)]),
   ("CNOT 0 to 1", "Qubits 0 and 1 are now entangled.", [G("cx", 0, 1)]),
   ("CNOT 1 to 2", "The entanglement spreads along the chain.", [G("cx", 1, 2)]),
   ("CNOT 2 to 3", "All four qubits agree: only 0000 and 1111 can be measured, each with probability 1/2. Using a chain instead of fanning out from qubit 0 means no routing SWAPs on hardware with nearest-neighbour coupling.", [G("cx", 2, 3)])]),
 "grover": dict(title="Grover search (3 qubits, target 101)", n=3, steps=[
   ("Uniform superposition", "Hadamards on every qubit give all 8 outcomes probability 1/8.", [G("h", 0), G("h", 1), G("h", 2)]),
   ("Oracle: flip the phase of 101", "The oracle marks the target by flipping its amplitude's sign. Probabilities are unchanged; the target is marked only by phase.", "oracle"),
   ("Diffusion: reflect about the mean", "Diffusion inverts every amplitude about their average, which raises the marked amplitude and lowers the others.", "diffusion"),
   ("Second oracle + diffusion", "Two rounds are optimal for 8 items (about (pi/4)*sqrt(8)). The marked state now has probability above 94%. A third round would overshoot and lower it.", "round")]),
}
def _grover_parts():
    full = algorithms.grover(3, "101", 1)["gates"] if isinstance(algorithms.grover(3, "101", 1), dict) else algorithms.grover(3, "101", 1)
    return full
def build(lid):
    L = LESSONS[lid]; n = L["n"]; gates = []; out = []
    if lid == "grover":
        c1 = algorithms.grover(3, "101", 1); c2 = algorithms.grover(3, "101", 2); g1, g2 = c1["gates"], c2["gates"]
        # split single-iteration circuit: prefix = 3 H, then oracle, then diffusion (by marker: first gate index after H layer)
        h = 3; per = len(g1) - h; orc = _split_oracle(g1[h:])
        parts = [g1[:h], g1[h:h + orc], g1[h + orc:], g2[len(g1):]]
        for (title, text, _), part in zip(L["steps"], parts): gates += part; out.append(_frame(title, text, n, gates, part))
        return dict(id=lid, title=L["title"], n=n, steps=out)
    for title, text, add in L["steps"]: gates += add; out.append(_frame(title, text, n, gates, add))
    return dict(id=lid, title=L["title"], n=n, steps=out)
def _split_oracle(g):
    """oracle = leading X's (for 0 bits), a multi-controlled Z, trailing X's"""
    for i, x in enumerate(g):
        if x["g"] in ("ccz", "mcz", "cz"): 
            j = i + 1
            while j < len(g) and g[j]["g"] == "x" and False: j += 1
            return j
    return len(g) // 2
def _frame(title, text, n, gates, added):
    c = dict(n=n, gates=list(gates)); psi = sim.statevector(c); b = sim.bloch(psi, n)
    return dict(title=title, text=text, circuit=c, added=len(added), probs={format(i, f"0{n}b"): round(float(abs(a) ** 2), 4) for i, a in enumerate(psi)},
                amps={format(i, f"0{n}b"): [round(float(a.real), 4), round(float(a.imag), 4)] for i, a in enumerate(psi) if abs(a) > 1e-4}, bloch=b, stats=sim.stats(c) if gates else None)
def catalog(): return [dict(id=k, title=v["title"], steps=len(v["steps"])) for k, v in LESSONS.items()] + [dict(id="cnot_reduction", title="Reducing CNOT count", steps=0)]
