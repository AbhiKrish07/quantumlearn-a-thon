"""Shared product-level schema for agent runs and workflow events.

The agents can keep emitting their detailed domain data, but every event now
has a stable event name and every completed run can be represented by the same
small shape.  This keeps the API, UI, persistence and report exporters from
having to reverse-engineer state from model-specific events.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Dict, Iterable, Optional

PHASES = ("plan", "generate", "validate", "transpile", "simulate", "analyze", "refine")
TERMINAL = ("completed", "failed", "cancelled")


def new_run(prompt: str, kind: str = "circuit", owner: Optional[str] = None) -> Dict[str, Any]:
    now = time.time()
    return {
        "run_id": uuid.uuid4().hex,
        "kind": kind,
        "prompt": prompt,
        "owner": owner,
        "status": "running",
        "current_phase": "plan",
        "phases": [{"id": p, "status": "pending", "started_at": None, "completed_at": None} for p in PHASES],
        "events": [],
        "errors": [],
        "created_at": now,
        "completed_at": None,
    }


def event(name: str, phase: Optional[str] = None, **data: Any) -> Dict[str, Any]:
    """Create a normalized event while preserving arbitrary domain payload."""
    out = {"event": name, "ts": time.time()}
    if phase: out["phase"] = phase
    out.update(data)
    return out


def apply_event(run: Dict[str, Any], ev: Dict[str, Any]) -> Dict[str, Any]:
    """Apply a normalized event to a run; safe for replay and persistence."""
    run.setdefault("events", []).append(ev)
    phase = ev.get("phase")
    phases = {p["id"]: p for p in run.setdefault("phases", [])}
    if phase in phases:
        run["current_phase"] = phase
        if ev["event"] == "phase_started":
            phases[phase]["status"] = "running"
            phases[phase]["started_at"] = ev.get("ts")
        elif ev["event"] == "phase_completed":
            phases[phase]["status"] = "completed"
            phases[phase]["completed_at"] = ev.get("ts")
        elif ev["event"] == "phase_failed":
            phases[phase]["status"] = "failed"
            phases[phase]["completed_at"] = ev.get("ts")
    if ev["event"] == "run_completed":
        run["status"] = "completed"; run["completed_at"] = ev.get("ts")
    elif ev["event"] == "run_failed":
        run["status"] = "failed"; run["completed_at"] = ev.get("ts")
        run.setdefault("errors", []).append(ev.get("error", "run failed"))
    elif ev["event"] == "run_cancelled":
        run["status"] = "cancelled"; run["completed_at"] = ev.get("ts")
    return run


def normalize_legacy_event(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Map the existing agent trace vocabulary to the shared event vocabulary."""
    agent, step = raw.get("agent", "orchestrator"), raw.get("step", "update")
    if step == "error": name = "run_failed"
    elif step == "final": name = "run_completed"
    elif step in ("plan", "circuit", "simulate", "analyze", "refine"):
        name = {"circuit": "circuit_generated", "simulate": "simulation_completed"}.get(step, step)
    elif step == "invalid": name = "phase_failed"
    else: name = "agent_message"
    phase = {"planner": "plan", "generator": "generate", "simulator": "simulate", "analyzer": "analyze", "refiner": "refine"}.get(agent)
    if step == "error": phase = phase or raw.get("phase")
    out = dict(raw)
    out["event"] = name
    if phase: out["phase"] = phase
    out["ts"] = raw.get("ts", time.time())
    return out


def validate_run(run: Dict[str, Any]) -> list[str]:
    errors = []
    if not run.get("run_id"): errors.append("run_id is required")
    if run.get("status") not in ("running",) + TERMINAL: errors.append("invalid run status")
    if not run.get("prompt"): errors.append("prompt is required")
    if run.get("current_phase") not in PHASES: errors.append("invalid current phase")
    return errors
