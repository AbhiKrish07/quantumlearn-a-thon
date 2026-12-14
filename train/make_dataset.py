"""Synthetic, programmatically-verified training data for the three structured JSON tasks the agent depends on.
 1. natural language -> circuit JSON      (label verified by the quantum simulator)
 2. paper abstract   -> reproduce spec    (label known by construction)
 3. experiment request -> experiment spec (label known by construction)
python3 train/make_dataset.py [N_per_task]"""
import sys, os, json, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import sim, algorithms as A, experiments as E
from verify import check
from circuit_agent import GEN_SYS
from reproduce import EXTRACT_SYS, _catalog_text
from agent import EXP_SYS
R = random.Random(11)
EXTRACT = EXTRACT_SYS + _catalog_text()
EXPSYS = EXP_SYS.replace("{catalog}", json.dumps({k: dict(what=v["desc"], params=v["params"]) for k, v in E.CATALOG.items()}))
LEAD = ["", "", "", "please ", "I need to ", "can you ", "could you ", "quickly ", "for my demo, "]
def lead(p): l = R.choice(LEAD); return (l + p[0].lower() + p[1:]) if l else p
def pick(*a): return R.choice(a)

# ---------- task 1: circuits ----------
def circ():
    k = R.choice(["ghz", "ghz", "bell", "basis", "plus", "grover", "grover", "grover", "qft", "swap"])
    if k == "ghz":
        n = R.randint(3, 6); lin = R.random() < .45; sp = dict(kind=k, n=n, linear=lin); c = sim.ghz(n) if lin else {"n": n, "gates": [{"g": "h", "q": [0]}] + [{"g": "cx", "q": [0, i]} for i in range(1, n)]}
        p = pick(f"Create a {n}-qubit GHZ state", f"Prepare a {n} qubit GHZ state", f"Build the {n}-qubit maximally entangled GHZ circuit", f"Generate a GHZ circuit on {n} qubits", f"Entangle {n} qubits into a GHZ state")
        if lin: p += pick(" optimized for linear hardware connectivity", " using only nearest-neighbour gates", " that needs no SWAPs on a line of qubits", " for a linear coupling map")
    elif k == "bell": sp = dict(kind=k, n=2); c = A.bell(); p = pick("Create a Bell state", "Prepare an entangled Bell pair", "Make a 2-qubit Bell state circuit", "Entangle two qubits")
    elif k == "basis":
        n = R.randint(2, 5); b = "".join(R.choice("01") for _ in range(n)); sp = dict(kind=k, n=n, bits=b); c = {"n": n, "gates": [{"g": "x", "q": [i]} for i, x in enumerate(b) if x == "1"]}
        p = pick(f"Prepare the computational basis state |{b}> on {n} qubits", f"Build a circuit that outputs {b} with certainty ({n} qubits)", f"Set {n} qubits to the bitstring {b}")
    elif k == "plus": n = R.randint(2, 5); sp = dict(kind=k, n=n); c = {"n": n, "gates": [{"g": "h", "q": [i]} for i in range(n)]}; p = pick(f"Put all {n} qubits into uniform superposition", f"Create an equal superposition over all {n}-qubit basis states", f"Apply Hadamard to every one of {n} qubits")
    elif k == "grover":
        n = R.randint(2, 4); m = "".join(R.choice("01") for _ in range(n)); sp = dict(kind=k, n=n, marked=m); c = A.grover(n, m)
        p = pick(f"Create a {n}-qubit Grover search circuit with marked state {m}", f"Grover's algorithm on {n} qubits searching for |{m}>", f"Build Grover search over {n} qubits where the marked item is {m}", f"Implement Grover search on {n} qubits to find {m}")
    elif k == "qft": n = R.randint(2, 5); sp = dict(kind=k, n=n); c = A.qft(n); p = pick(f"Build a {n}-qubit quantum Fourier transform", f"Implement the QFT on {n} qubits", f"Create a {n} qubit QFT circuit")
    else:
        n = R.randint(3, 5); a, b = R.sample(range(n), 2); sp = dict(kind="swap", n=n, a=a, b=b); c = {"n": n, "gates": [{"g": "swap", "q": [a, b]}]}; p = f"On {n} qubits, swap the states of qubit {a} and qubit {b}"
    return lead(p), sp, c

# ---------- task 2: abstract -> spec ----------
ABS = {
 "barren_plateau": ([
   "We show that for a wide class of random parameterized quantum circuits the gradient of the cost function vanishes exponentially with the number of qubits, making training with gradient-based optimizers infeasible.",
   "Variational quantum algorithms suffer from barren plateaus: the variance of the cost gradient decays exponentially in the system size when the {c} cost function is used with deep random ansatze.",
   "We analyze trainability of parameterized circuits and prove that {c} observables lead to gradients whose variance scales {sc} with the number of qubits."], "exponential_decay"),
 "grover_curve": ([
   "We study Grover's search algorithm for unstructured search and show that the optimal number of iterations is about pi/4 times the square root of the database size N, giving a quadratic speedup over classical search.",
   "Amplitude amplification boosts the success probability of finding a marked item among {N} candidates after O(sqrt(N)) oracle queries; we analyse the success probability as a function of the iteration count.",
   "We revisit quantum search and characterise how the probability of measuring the marked state oscillates with the number of Grover iterations."], "optimal_iterations"),
 "vqe": ([
   "We use the variational quantum eigensolver with a hardware-efficient ansatz to estimate the ground-state energy of a transverse-field Ising chain and show that the energy converges to the exact value.",
   "A hybrid quantum-classical optimisation loop prepares a parameterised trial state and minimises the energy expectation of a spin Hamiltonian using parameter-shift gradients.",
   "We benchmark VQE on small spin chains and report convergence of the optimised energy towards the exact diagonalisation result."], "converges"),
 "noise_sweep": ([
   "We characterise how depolarizing gate noise degrades the fidelity of multi-qubit entangled GHZ states prepared on near-term devices.",
   "Entanglement generation under gate errors: the probability of obtaining the ideal GHZ outcomes falls steadily as the per-gate error rate increases."], "degrades"),
}
NEG = ["We propose a new surface-code decoder based on neural networks and evaluate its logical error rate on experimental syndrome data from a superconducting processor.",
       "We report the fabrication of a transmon qubit with improved coherence times using a new tantalum-based materials process and measure T1 and T2 across 40 devices.",
       "A device-independent quantum key distribution protocol is proven secure against collective attacks; we derive finite-key bounds.",
       "We demonstrate trapped-ion shuttling between zones of a segmented trap with sub-microsecond transport times.",
       "This survey reviews quantum error correction codes and their experimental implementations across platforms.",
       "We study quantum chemistry on a 50-qubit machine and compare resource estimates for FeMoco with classical coupled-cluster methods."]
TITLE = {"barren_plateau": ["Barren plateaus in training landscapes", "Trainability of variational circuits", "Gradient scaling in parameterized quantum circuits"], "grover_curve": ["Quantum search and amplitude amplification", "Optimal iterations in Grover search", "Unstructured search revisited"],
         "vqe": ["VQE for spin chains", "Hybrid eigensolvers on near-term hardware", "Variational ground states"], "noise_sweep": ["Noise and GHZ entanglement", "Gate errors and multi-qubit fidelity"]}
INTRO = ["Near-term quantum devices are noisy and small.", "Quantum algorithms promise advantages over classical methods.", "Recent progress in superconducting and trapped-ion hardware motivates this study.", "Understanding scaling behaviour is crucial for practical quantum computing.", "Theoretical analysis of quantum algorithms often relies on idealised assumptions.", "Hybrid quantum-classical methods are a leading candidate for early applications."]
OUTRO = ["Our numerical simulations support the analytical results.", "We discuss implications for near-term devices.", "The results hold for systems of up to several tens of qubits.", "We outline open problems and mitigation strategies.", "Code and data are available from the authors.", "We conclude with a discussion of limitations."]
def spec_row():
    if R.random() < .18:
        t = (R.choice(INTRO) + " " if R.random() < .5 else "") + R.choice(NEG) + (" " + R.choice(OUTRO) if R.random() < .5 else ""); sp = dict(experiment=None, params={}, claim=dict(type="none", text=""), faithfulness="not_simulatable", assumptions=[], missing_details=["no catalog experiment matches this paper"]); return f"TITLE: {pick('A new approach', 'Experimental results', 'Protocol analysis', 'Survey')}\nABSTRACT: {t}", sp
    k = R.choice(list(ABS)); tpl, ct = ABS[k]; c = R.choice(["global", "local"]); N = 2 ** R.randint(3, 6)
    ab = R.choice(tpl).format(c=c, sc="exponentially" if c == "global" else "polynomially", N=N)
    ab = (R.choice(INTRO) + " " if R.random() < .6 else "") + ab + (" " + R.choice(OUTRO) if R.random() < .6 else "")
    params = {}; claim = {"type": ct}
    if k == "barren_plateau":
        params = {"cost": c}; claim["text"] = "gradient variance vanishes exponentially with the number of qubits" if c == "global" else "gradient variance scales only polynomially for local cost functions"
        if c == "local": claim["type"] = "exponential_decay"
        ass = ["hardware-efficient RY/RZ+CZ ansatz instead of the paper's circuit class", "random uniform parameter initialisation"]; miss = ["exact ansatz", "depth scaling"]; f = "approximate"
    elif k == "grover_curve": claim["text"] = "optimal iteration count is about (pi/4) sqrt(N)"; ass = ["single marked item"]; miss = []; f = "exact"
    elif k == "vqe": claim["text"] = "VQE converges to the ground-state energy"; ass = ["transverse-field Ising Hamiltonian as the test problem"]; miss = ["Hamiltonian from the paper"]; f = "approximate"
    else: claim["text"] = "success probability degrades as gate noise increases"; ass = ["depolarizing noise model"]; miss = ["device-specific error rates"]; f = "approximate"
    return f"TITLE: {R.choice(TITLE[k])}\nABSTRACT: {ab}", dict(experiment=k, params=params, claim=claim, faithfulness=f, assumptions=ass, missing_details=miss)

# ---------- task 3: request -> experiment ----------
def exp_row():
    k = R.choice(["grover_curve", "barren_plateau", "vqe", "noise_sweep"])
    if k == "grover_curve":
        n = R.randint(2, 5); m = "".join(R.choice("01") for _ in range(n)); return pick(f"show how Grover success probability changes with iterations on {n} qubits, marked {m}", f"plot Grover's success probability vs iteration count, n={n}, marked state {m}", f"simulate Grover search for {m}"), dict(kind=k, params=dict(n=n, marked=m) if "simulate Grover" not in "" else dict(n=n, marked=m))
    if k == "barren_plateau":
        c = R.choice(["global", "local"]); return pick(f"measure gradient variance versus qubit count with a {c} cost", f"does the {c} cost function show barren plateaus? simulate it", f"gradient variance scaling for the {c} cost"), dict(kind=k, params=dict(cost=c))
    if k == "vqe":
        n = R.randint(2, 4); return pick(f"run VQE on a {n}-qubit transverse field Ising chain", f"minimise the energy of a {n} qubit spin chain with a variational circuit", f"VQE convergence for {n} qubits"), dict(kind=k, params=dict(n=n))
    n = R.randint(2, 5); return pick(f"how does gate noise affect a {n}-qubit GHZ state", f"sweep depolarizing noise on GHZ with {n} qubits"), dict(kind=k, params=dict(n=n))

def msg(sys_, user, ans): return {"messages": [{"role": "system", "content": sys_}, {"role": "user", "content": user}, {"role": "assistant", "content": ans}]}

if __name__ == "__main__":
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 1200; out = os.path.join(HERE, "data"); os.makedirs(out, exist_ok=True)
    rows, seen = [], set()
    def add(task, user, ans, meta):
        key = (task, user)
        if key in seen: return False
        seen.add(key); rows.append(dict(task=task, user=user, ans=ans, meta=meta)); return True
    for task, gen in (("circuit", None), ("spec", None), ("exp", None)):
        got, tries = 0, 0
        while got < N and tries < N * 60:
            tries += 1
            if task == "circuit":
                p, sp, c = circ()
                if not check(sp, c)["correct"]: continue
                got += add(task, f"REQUEST: {p}", json.dumps(c, separators=(",", ":")), sp)
            elif task == "spec": u, sp = spec_row(); got += add(task, u, json.dumps(sp, separators=(",", ":")), sp)
            else: u, sp = exp_row(); got += add(task, f"REQUEST: {u}", json.dumps(sp, separators=(",", ":")), sp)
        print(task, got, "unique examples")
    R.shuffle(rows); n = len(rows); parts = dict(train=rows[: int(n * .88)], valid=rows[int(n * .88): int(n * .94)], eval=rows[int(n * .94):])
    SYS = dict(circuit=GEN_SYS, spec=EXTRACT, exp=EXPSYS)
    for name, part in parts.items():
        with open(f"{out}/{name}.jsonl", "w") as f:
            for r in part: f.write(json.dumps(msg(SYS[r["task"]], r["user"], r["ans"]) if name != "eval" else dict(r, system=SYS[r["task"]])) + "\n")
    print({k: len(v) for k, v in parts.items()})
