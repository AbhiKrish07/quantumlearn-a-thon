# Qubit Research
**From research questions to checked, executable, reproducible quantum experiments.**
Track 08: Agentic AI in Quantum Computing

## The problem
Quantum research is scattered. You read papers in one place, work the maths in another, code circuits in a third, and judge the results alone. Language models make it worse when they invent citations and derivations that look right.

## What we built
A workspace that follows one question from literature to hardware, and checks itself at each step. Ask in plain language or attach a paper. The agent finds papers, writes an answer where every claim points to a source, explains the maths and checks it by computation, builds the circuit, runs it, and shows what the results do and do not support.

## Features
- **Conversation first, agents on request.** Plain messages are a normal chat. Slash commands start agents: `/research`, `/study`, `/agent` (picks the workflow), `/orchestrate` (planner, parallel researchers, supervisor, second-model verifier), `/circuit`, `/simulate`, `/reproduce`, `/advantage`, `/review`, `/task`, `/web`.
- **Research retrieval you can audit.** arXiv, OpenAlex, Semantic Scholar and the web, ranked by keyword + embedding relevance with exact-name boosting, plus one hop of citation chasing. Notes must quote the source; unquoted notes are dropped. Every citation is resolved, and unresolved numbers are removed.
- **Maths that is checked.** Derivations are explained step by step, and equations are verified numerically and symbolically (SymPy).
- **Self-check.** The agent compares its own answer with the full text of the papers it retrieved and flags what is not covered.
- **Circuits from words.** Describe a circuit; the agent builds it, simulates it, checks it against what you asked, and refines it. Or build it by dragging gates.
- **Visual simulation.** Circuit diagram, 3D circuit, state vector, Bloch spheres, measurement probabilities, noise controls.
- **Qiskit lab and hardware.** Route a circuit onto a linear chip, compare gate cost, run ideal and noisy, then run on a noisy emulator or on real IQM Garnet hardware through IQM Resonance (confirmation required).
- **Quantum advantage experiments.** Grover vs classical search, state-memory growth, simulation cost, with fitted scaling exponents from simulation.
- **Paper review.** Check a draft's claims against a source library (a fixed one, one found automatically for the topic, or the papers from your last research answer), with quote, page, verdict and suggested fix. Export a revised paper as PDF.
- **Reproducible reports.** Every run is saved with its code, circuit, settings, seed, results and citations. Compare runs side by side, export a PDF or a notebook, share a read-only link.
- **Workspace.** Rename chats, open the Simulator or Review beside the conversation, and take a guided tour.

## How it works
A routing layer sends each task to the right open or closed model and never names them in the interface. Numbers come from running the circuit, never from a model's guess. Language models write and plan; code checks.

## Evidence
- Benchmark of 51 questions: concept coverage 96%, citations that resolve 96%, all 6 false-premise questions handled. (Some cases were drafted by the team and need expert review.)
- Planner fine-tune: 20% to 85% valid structured plans on 40 held-out examples.
- Real hardware: a Bell pair run on IQM Garnet returned 97 of 100 shots in 00 or 11.
- Honest limits: on our 12-question comparison the agent matched a plain chatbot on concept coverage. Its advantage is provenance and verification, not recall, and it is slower.

## Why it matters
Students and researchers can do more than read about quantum computing. They can test an idea, see what happens, check what supports it, and reproduce it.
