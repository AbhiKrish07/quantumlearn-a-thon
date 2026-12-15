"""Offline simulator comparison. Run: python3 -m bench.phase8

Snapshots bf72df5:sim.py via git show and the working sim.py into temporary,
uniquely named imports; never checks out a revision. Timing is descriptive,
not a performance assertion. No models, retrieval, or network are exercised.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "bf72df5"
SEED = 20261215
SHOTS = 1024
TOL = 1e-10


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args]).decode().strip()


def digest(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def simulators():
    sources = {
        "baseline": subprocess.check_output(["git", "-C", str(ROOT), "show", f"{BASELINE}:sim.py"]),
        "current": (ROOT / "sim.py").read_bytes(),
    }
    with tempfile.TemporaryDirectory(prefix="qra-phase8-") as directory:
        modules = {}
        for name, source in sources.items():
            path = Path(directory) / f"{name}_sim.py"
            path.write_bytes(source)
            spec = importlib.util.spec_from_file_location(f"phase8_{name}_sim", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules[name] = module
        yield modules, {name: digest(src) for name, src in sources.items()}


def builders():
    # The existing circuit builders are shared by both simulators; only sim.py
    # is the historical comparison. No application/server modules are loaded.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import algorithms
    return algorithms


def cases():
    a = builders()
    result = {}
    for name, n in (("bell", 2), ("ghz5", 5)):
        circuit = {"n": n, "gates": [{"g": "h", "q": [0]}] +
                   [{"g": "cx", "q": [0, q]} for q in range(1, n)]}
        reference = np.zeros(2 ** n, complex)
        reference[[0, -1]] = 1 / np.sqrt(2)
        result[name] = (circuit, reference)
    for n, marked, k in ((2, 1, 1), (3, 5, 2), (4, 9, 3)):
        theta = np.arcsin(1 / np.sqrt(2 ** n))
        reference = np.full(2 ** n, np.cos((2 * k + 1) * theta) / np.sqrt(2 ** n - 1), complex)
        reference[marked] = np.sin((2 * k + 1) * theta)
        result[f"grover{n}"] = (a.grover(n, marked, k), reference)
    # Every computational basis input, not only QFT|0> (uniform probabilities).
    for x in range(8):
        prep = [{"g": "x", "q": [q]} for q in range(3) if x & (1 << (2 - q))]
        circuit = {"n": 3, "gates": prep + a.qft(3)["gates"]}
        reference = np.exp(2j * np.pi * x * np.arange(8) / 8) / np.sqrt(8)
        result[f"qft3_input{x}"] = (circuit, reference)
    return result


def compare_state(actual, expected):
    norm_error = float(abs(np.vdot(actual, actual).real - 1))
    overlap = np.vdot(expected, actual)
    phase = overlap / abs(overlap) if abs(overlap) else 1
    error = float(np.max(np.abs(actual - phase * expected)))
    return {"fidelity": float(abs(overlap) ** 2), "norm_error": norm_error,
            "max_amplitude_error_up_to_global_phase": error,
            "passed": bool(error <= TOL and norm_error <= TOL)}


def qml_check(sim, seed=SEED):
    a = builders()
    params = np.random.default_rng(seed).uniform(-1.2, 1.2, 8)
    # A small supervised prediction objective: mean <Z0> after input RY encoding
    # and the existing 2-qubit, 2-layer VQC, weighted by fixed binary labels.
    inputs, labels = [[0.2, -0.4], [0.7, 0.3], [-0.5, 0.9]], [1, -1, 1]

    def cost(p):
        values = []
        for features, label in zip(inputs, labels):
            encoding = [{"g": "ry", "q": [q], "theta": v} for q, v in enumerate(features)]
            c = a.vqc(2, 2, p)
            c = {"n": 2, "gates": encoding + c["gates"]}
            values.append(label * sim.pauli_expect(sim.statevector(c), "ZI", 2))
        return float(np.mean(values))

    shift, finite = [], []
    h = 1e-5
    for i in range(len(params)):
        delta = np.zeros_like(params)
        delta[i] = np.pi / 2
        shift.append((cost(params + delta) - cost(params - delta)) / 2)
        delta[i] = h
        finite.append((cost(params + delta) - cost(params - delta)) / (2 * h))
    error = float(np.max(np.abs(np.array(shift) - finite)))
    return {"objective": "mean(label * <ZI>); RY feature encoding + existing vqc(2,2)",
            "inputs": inputs, "labels": labels, "parameters": params.tolist(),
            "parameter_shift": shift, "central_finite_difference": finite,
            "finite_difference_step": h, "max_absolute_error": error,
            "tolerance": 1e-7, "passed": error < 1e-7}


def correctness(sim, suite, seed):
    theory = {name: compare_state(sim.statevector(c), ref) for name, (c, ref) in suite.items()}
    transpilation = {}
    for name, (c, _) in suite.items():
        if name == "grover4":  # documented >3-control routing limitation
            continue
        routed = sim.transpile_linear(c)
        row = compare_state(sim.statevector(routed), sim.statevector(c))
        row["linear_connectivity"] = all(len(g["q"]) == 1 or
                                         (len(g["q"]) == 2 and abs(g["q"][0] - g["q"][1]) == 1)
                                         for g in routed["gates"])
        row["passed"] = row["passed"] and row["linear_connectivity"]
        row["routed_gates"] = len(routed["gates"])
        transpilation[name] = row
    kwargs = dict(shots=SHOTS, noise=0.025, noise2=0.04, readout=0.01, seed=seed)
    counts = sim.run_shots(suite["bell"][0], **kwargs)
    repeated = sim.run_shots(suite["bell"][0], **kwargs)
    noise = {**kwargs, "counts": counts, "returned_shots": sum(counts.values()),
             "seed_reproducible": counts == repeated,
             "passed": sum(counts.values()) == SHOTS and counts == repeated}
    qml = qml_check(sim, seed)
    passed = all(r["passed"] for r in [*theory.values(), *transpilation.values(), noise, qml])
    return {"theory": theory, "transpilation": transpilation,
            "transpilation_excluded": {"grover4": "4-qubit mcz routing unsupported"},
            "noisy_shots": noise, "qml_gradient": qml, "passed": passed}


def latency(modules, suite, repetitions, warmup, seed):
    tasks = {f"statevector/{name}": (lambda m, c=c: m.statevector(c))
             for name, (c, _) in suite.items()}
    tasks["transpile/ghz5"] = lambda m: m.transpile_linear(suite["ghz5"][0])
    tasks["noisy/bell_1024_requested"] = lambda m: m.run_shots(
        suite["bell"][0], shots=SHOTS, noise=0.025, noise2=0.04, readout=0.01, seed=seed)
    result = {}
    for name, task in tasks.items():
        samples = {side: [] for side in modules}
        for _ in range(warmup):
            for module in modules.values():
                task(module)
        for i in range(repetitions):
            # Alternate which version runs first to reduce systematic order bias.
            for side in list(modules)[::1 if i % 2 == 0 else -1]:
                start = time.perf_counter_ns()
                task(modules[side])
                samples[side].append((time.perf_counter_ns() - start) / 1e6)
        result[name] = {side: {"samples_ms": values, "p50_ms": float(np.percentile(values, 50)),
                              "p95_ms": float(np.percentile(values, 95))} for side, values in samples.items()}
        result[name]["baseline_over_current_p50"] = result[name]["baseline"]["p50_ms"] / result[name]["current"]["p50_ms"]
    return result


def run(repetitions=9, warmup=2, seed=SEED):
    if repetitions < 5 or warmup < 1:
        raise ValueError("Require at least 5 repetitions and 1 warmup")
    start_status = git("status", "--porcelain=v1", "--untracked-files=all")
    suite = cases()
    with simulators() as (modules, hashes):
        result = {"schema_version": 1, "metadata": {
            "utc": datetime.now(timezone.utc).isoformat(), "baseline_commit": git("rev-parse", BASELINE),
            "current_commit": git("rev-parse", "HEAD"), "current_source": "working tree snapshot",
            "dirty": bool(start_status), "git_status_before": start_status.splitlines(),
            "sim_sha256": hashes, "algorithms_sha256": digest((ROOT / "algorithms.py").read_bytes()),
            "benchmark_sha256": digest(Path(__file__).read_bytes()),
            "python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
            "machine": platform.machine(), "processor": platform.processor(), "cpu_count": os.cpu_count(),
            "thread_environment": {k: os.environ.get(k) for k in
                                   ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}},
            "protocol": {"seed": seed, "requested_shots": SHOTS, "repetitions": repetitions,
                         "warmup_per_workload_per_version": warmup, "clock": "perf_counter_ns",
                         "percentiles": "numpy.percentile, linear interpolation", "state_tolerance": TOL,
                         "offline": True, "scope": "sim.py only; shared current algorithms builders",
                         "caveats": ["Latency is host-dependent; no speed threshold or model/network claims.",
                                     "Noisy timing uses requested shots; inspect returned counts before comparing throughput.",
                                     "Noise reuses at most 300 trajectories; samples are not independent trajectories."]},
            "correctness": {side: correctness(module, suite, seed) for side, module in modules.items()},
            "latency": latency(modules, suite, repetitions, warmup, seed)}
    result["metadata"]["git_status_after"] = git("status", "--porcelain=v1", "--untracked-files=all").splitlines()
    result["metadata"]["working_sim_unchanged_during_run"] = digest((ROOT / "sim.py").read_bytes()) == hashes["current"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=9)
    parser.add_argument("--warmup", type=int, default=2)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--output", type=Path, default=ROOT / "bench" / "phase8_results.json")
    args = parser.parse_args()
    result = run(args.repetitions, args.warmup, args.seed)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "correctness": {
        side: value["passed"] for side, value in result["correctness"].items()}}, indent=2))
    return 0 if result["correctness"]["current"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
