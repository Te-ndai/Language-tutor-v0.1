"""
Chain program parser, DAG compiler, capability checks.
Deterministic: same chain + registry → same plan every time.
"""

import json
import hashlib
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field

from runtime.registry import loader
from runtime.core.types import hash_object

@dataclass
class Step:
    id: str
    call: str          # command name e.g., "proc.spawn"
    args: Dict[str, Any]
    effect: str        # PURE, CPU, IO_ASYNC
    deps: List[str] = field(default_factory=list)   # step ids this depends on
    output_type: str = ""

@dataclass
class Plan:
    steps: List[Step]
    dag: Dict[str, List[str]]   # adjacency: step_id -> [dependent step_ids]
    entry_step: Optional[str] = None

def parse_chain(chain_src: str) -> Plan:
    """
    Parse chain source (block form YAML-like JSON) into a Plan.
    Expected format:
    {
      "steps": {
        "s1": {"call": "proc.self", "args": {}},
        "s2": {"call": "time.now_tick", "args": {}, "after": ["s1"]}
      }
    }
    Or for simple dot pipeline:
    "step1 | step2 | step3"  (we'll support later)
    """
    if isinstance(chain_src, str) and chain_src.strip().startswith("{"):
        # Assume JSON block form
        data = json.loads(chain_src)
    elif isinstance(chain_src, dict):
        data = chain_src
    else:
        raise ValueError("Chain must be JSON object or dict with 'steps'")

    steps_dict = data.get("steps", {})
    if not steps_dict:
        raise ValueError("Chain must contain 'steps' mapping")

    steps: List[Step] = []
    step_ids: Set[str] = set()

    # First pass: create Step objects without deps
    for sid, sdef in steps_dict.items():
        call = sdef.get("call")
        if not call:
            raise ValueError(f"Step {sid} missing 'call'")
        cmd = loader.get_command(call)
        if not cmd:
            raise ValueError(f"Unknown command '{call}' in step {sid}")
        effect = cmd["effect"]
        args = sdef.get("args", {})
        # Validate args against input types (stub for now)
        output_type = cmd.get("output", "Unit@1.0.0")
        steps.append(Step(id=sid, call=call, args=args, effect=effect, output_type=output_type))
        step_ids.add(sid)

    # Build dependency graph from 'after' fields
    dag: Dict[str, List[str]] = {sid: [] for sid in step_ids}
    for sid, sdef in steps_dict.items():
        after = sdef.get("after", [])
        if isinstance(after, str):
            after = [after]
        for dep_id in after:
            if dep_id not in step_ids:
                raise ValueError(f"Step {sid} depends on unknown step {dep_id}")
            dag[dep_id].append(sid)
            # Update Step object deps
            for step in steps:
                if step.id == sid:
                    if dep_id not in step.deps:
                        step.deps.append(dep_id)

    # Determine entry step(s): steps with no incoming edges
    has_incoming = set()
    for deps in dag.values():
        has_incoming.update(deps)
    entry_steps = [sid for sid in step_ids if sid not in has_incoming]
    if not entry_steps:
        raise ValueError("Chain has cycles or no entry point")
    entry_step = entry_steps[0]  # For v1, assume single entry

    # Sort steps topologically for execution order
    sorted_ids = _topological_sort(dag, step_ids)
    ordered_steps = [next(s for s in steps if s.id == sid) for sid in sorted_ids]

    return Plan(steps=ordered_steps, dag=dag, entry_step=entry_step)

def _topological_sort(dag: Dict[str, List[str]], all_nodes: Set[str]) -> List[str]:
    """Kahn's algorithm."""
    in_degree = {n: 0 for n in all_nodes}
    for n, deps in dag.items():
        for d in deps:
            in_degree[d] += 1
    queue = [n for n in all_nodes if in_degree[n] == 0]
    result = []
    while queue:
        n = queue.pop(0)
        result.append(n)
        for m in dag.get(n, []):
            in_degree[m] -= 1
            if in_degree[m] == 0:
                queue.append(m)
    if len(result) != len(all_nodes):
        raise ValueError("Cycle detected in DAG")
    return result

def hash_plan(plan: Plan) -> str:
    """Deterministic hash of the entire plan."""
    plan_dict = {
        "steps": [
            {"id": s.id, "call": s.call, "args": s.args, "deps": s.deps}
            for s in plan.steps
        ]
    }
    return hash_object(plan_dict)
