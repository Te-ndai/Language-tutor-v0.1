#!/usr/bin/env python3
"""
Phase 3 Bootstrap: Planner & Executor
Parses chain programs into DAGs and executes steps with tick budgets.
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
RUNTIME_DIR = PROJECT_ROOT / "runtime"
CORE_DIR = RUNTIME_DIR / "core"
DASHBOARD_DIR = RUNTIME_DIR / "dashboard"

# Ensure core exists
CORE_DIR.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# 1. algorithm.py – chain parser and DAG builder
# ----------------------------------------------------------------------
algorithm_py = '''"""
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
'''

with open(CORE_DIR / "algorithm.py", "w") as f:
    f.write(algorithm_py)

# ----------------------------------------------------------------------
# 2. executor.py – step execution with tick budget and async
# ----------------------------------------------------------------------
executor_py = '''"""
Step executor respecting tick budgets and handling IO_ASYNC split-phase.
Integrates with kernel journal.
"""

import time
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass
from enum import Enum

from runtime.registry import loader
from runtime.core.algorithm import Plan, Step
from runtime.kernel import now_tick, processes, send as kernel_send
from runtime.journal import append_event

class StepResult(Enum):
    COMPLETED = "completed"
    BLOCKED_IO = "blocked_io"   # waiting for async IO
    YIELD_BUDGET = "yield_budget"

@dataclass
class ExecutionContext:
    pid: int
    plan: Plan
    step_index: int = 0
    async_handle: Optional[str] = None   # handle for pending IO
    result_cache: Dict[str, Any] = None  # step_id -> output value

    def __post_init__(self):
        if self.result_cache is None:
            self.result_cache = {}

class Executor:
    def __init__(self, kernel_api: Any = None):
        self.kernel = kernel_api or _DefaultKernelAPI()
        self.io_pending: Dict[str, Callable] = {}   # handle -> callback when IO completes

    def execute_step(self, ctx: ExecutionContext, budget_ticks: int) -> StepResult:
        """
        Run one step (or part of step) within budget_ticks.
        Returns COMPLETED if step finished, BLOCKED_IO if waiting, YIELD_BUDGET if out of ticks.
        """
        if ctx.step_index >= len(ctx.plan.steps):
            return StepResult.COMPLETED

        step = ctx.plan.steps[ctx.step_index]

        # If this step has dependencies, ensure they are in result_cache
        for dep in step.deps:
            if dep not in ctx.result_cache:
                # Should not happen if topological order is correct
                raise RuntimeError(f"Step {step.id} depends on {dep} which hasn't run")

        # Resolve args: substitute $step_id.output for references
        resolved_args = self._resolve_args(step.args, ctx.result_cache)

        # Determine effect and execute
        if step.effect == "PURE" or step.effect == "CPU":
            # Synchronous: runs immediately, consumes 1 tick (simplified)
            result = self._invoke_command(step.call, resolved_args)
            ctx.result_cache[step.id] = result
            append_event({
                "type": "STEP_COMPLETED",
                "pid": ctx.pid,
                "step_id": step.id,
                "call": step.call,
                "result": result,
                "tick": now_tick()
            })
            ctx.step_index += 1
            return StepResult.COMPLETED

        elif step.effect == "IO_ASYNC":
            # Split-phase: start IO, get handle, block process
            if ctx.async_handle is None:
                # First phase: start IO
                handle = self._start_async(step.call, resolved_args)
                ctx.async_handle = handle
                append_event({
                    "type": "IO_STARTED",
                    "pid": ctx.pid,
                    "step_id": step.id,
                    "handle": handle,
                    "tick": now_tick()
                })
                # Register callback for when IO completes
                self.io_pending[handle] = lambda result: self._io_complete(ctx, step, result)
                return StepResult.BLOCKED_IO
            else:
                # Second phase: check if IO completed
                # In a real kernel, this would be triggered by an IO_READY event.
                # Here we just check if the handle is still pending.
                if ctx.async_handle in self.io_pending:
                    return StepResult.BLOCKED_IO  # still waiting
                else:
                    # IO completed, result should be in cache
                    ctx.step_index += 1
                    ctx.async_handle = None
                    return StepResult.COMPLETED
        else:
            raise ValueError(f"Unknown effect {step.effect}")

    def _resolve_args(self, args: Dict[str, Any], cache: Dict[str, Any]) -> Dict[str, Any]:
        """Resolve $step_id references."""
        resolved = {}
        for k, v in args.items():
            if isinstance(v, str) and v.startswith("$"):
                ref_step = v[1:]
                if ref_step not in cache:
                    raise ValueError(f"Reference to unresolved step {ref_step}")
                resolved[k] = cache[ref_step]
            else:
                resolved[k] = v
        return resolved

    def _invoke_command(self, call: str, args: Dict[str, Any]) -> Any:
        """Look up implementation and call it."""
        impl = loader.get_implementation(call)
        if not impl:
            raise ValueError(f"No implementation for command {call}")
        # Dynamic import (simplified: use already imported kernel functions)
        if call == "proc.spawn":
            from runtime.kernel import spawn
            return spawn(args.get("app_id"), args.get("entry_chain"), args.get("capability_grant", ""))
        elif call == "proc.send":
            from runtime.kernel import send
            return send(args["pid"], args["event"])
        elif call == "proc.self":
            from runtime.kernel import self as proc_self
            return proc_self()
        elif call == "time.now_tick":
            from runtime.kernel import now_tick
            return now_tick()
        elif call == "time.sleep_ticks":
            from runtime.kernel import sleep_ticks
            sleep_ticks(args["ticks"])
            return None
        else:
            # Placeholder for future commands
            print(f"Warning: unimplemented command {call}")
            return None

    def _start_async(self, call: str, args: Dict[str, Any]) -> str:
        """Start async operation, return a handle."""
        # For demo, we'll simulate sleep_ticks as async (it's actually CPU but we treat as IO for illustration)
        import uuid
        handle = str(uuid.uuid4())
        if call == "time.sleep_ticks":
            # Simulate async: schedule completion after some ticks
            # In real system, kernel would manage this
            self.io_pending[handle] = None
        return handle

    def _io_complete(self, ctx: ExecutionContext, step: Step, result: Any):
        """Called when IO finishes; stores result and clears handle."""
        ctx.result_cache[step.id] = result
        if ctx.async_handle in self.io_pending:
            del self.io_pending[ctx.async_handle]
        append_event({
            "type": "IO_COMPLETED",
            "pid": ctx.pid,
            "step_id": step.id,
            "result": result,
            "tick": now_tick()
        })

class _DefaultKernelAPI:
    """Fallback if kernel not fully wired."""
    def spawn(self, *args, **kwargs):
        from runtime.kernel import spawn
        return spawn(*args, **kwargs)
    def send(self, *args, **kwargs):
        from runtime.kernel import send
        return send(*args, **kwargs)
'''

with open(CORE_DIR / "executor.py", "w") as f:
    f.write(executor_py)

# ----------------------------------------------------------------------
# 3. Update dashboard terminal to add simulate and run commands
# ----------------------------------------------------------------------
terminal_py_path = DASHBOARD_DIR / "terminal.py"
if terminal_py_path.exists():
    # Read existing content and append new commands
    with open(terminal_py_path, "r") as f:
        content = f.read()
    # Add new functions and update main
    new_content = content.replace(
        'if __name__ == "__main__":',
        '''
def cmd_simulate(chain_json: str):
    """Simulate chain compilation without executing."""
    from runtime.core.algorithm import parse_chain
    try:
        plan = parse_chain(chain_json)
        print("Plan compiled successfully.")
        print(f"Steps ({len(plan.steps)}):")
        for step in plan.steps:
            deps = ", ".join(step.deps) if step.deps else "none"
            print(f"  {step.id}: {step.call} (deps: {deps})")
        print(f"Entry: {plan.entry_step}")
    except Exception as e:
        print(f"Compilation failed: {e}")

def cmd_run(chain_json: str):
    """Execute a chain in a new process."""
    from runtime.core.algorithm import parse_chain
    from runtime.core.executor import Executor, ExecutionContext
    from runtime.kernel import spawn, run_forever, processes, now_tick

    plan = parse_chain(chain_json)
    # Spawn a process that will execute the chain
    pid = spawn("chain:" + chain_json[:20])
    # In a real implementation, the process would have its own executor loop.
    # For now, we manually run the executor in the context of the kernel.
    # We'll simulate by creating an ExecutionContext and stepping through.
    ctx = ExecutionContext(pid=pid, plan=plan)
    executor = Executor()
    # Run until completion (simplified)
    while ctx.step_index < len(plan.steps):
        result = executor.execute_step(ctx, budget_ticks=10)
        if result.value == "blocked_io":
            print(f"Step blocked on IO at tick {now_tick()}")
            # In real kernel, process would yield; we just break for demo
            break
    print(f"Chain execution paused/completed. Process {pid} state: {processes[pid].state}")

if __name__ == "__main__":
''')
    # Also update usage print
    new_content = new_content.replace(
        'print("Commands: types, commands, validate")',
        'print("Commands: types, commands, validate, simulate <chain-json>, run <chain-json>")'
    )
    # Add command dispatch
    new_content = new_content.replace(
        'elif cmd == "validate":',
        'elif cmd == "simulate":\n        if len(sys.argv) < 3:\n            print("Usage: simulate \'{\\"steps\\":...}\'")\n            return\n        cmd_simulate(sys.argv[2])\n    elif cmd == "run":\n        if len(sys.argv) < 3:\n            print("Usage: run \'{\\"steps\\":...}\'")\n            return\n        cmd_run(sys.argv[2])\n    elif cmd == "validate":'
    )
    with open(terminal_py_path, "w") as f:
        f.write(new_content)
else:
    print("terminal.py not found; skipping update.")

# ----------------------------------------------------------------------
# 4. Create a test script for Phase 3 verification
# ----------------------------------------------------------------------
test_phase3_py = '''#!/usr/bin/env python3
"""Test Phase 3: parse and execute a simple chain."""

import sys
sys.path.insert(0, '.')

from runtime.core.algorithm import parse_chain
from runtime.core.executor import Executor, ExecutionContext
from runtime.kernel import spawn, processes, now_tick

# A chain that spawns a process and gets current tick
chain = {
    "steps": {
        "s1": {"call": "time.now_tick", "args": {}},
        "s2": {"call": "proc.self", "args": {}},
        "s3": {"call": "proc.spawn", "args": {"app_id": "test", "entry_chain": "test"}, "after": ["s1"]}
    }
}

print("Parsing chain...")
plan = parse_chain(chain)
print("Plan valid. Steps:", [s.id for s in plan.steps])

# Simulate execution in a new process
pid = spawn("chain:test")
print(f"Spawned process {pid}")

ctx = ExecutionContext(pid=pid, plan=plan)
executor = Executor()

print("Executing steps...")
while ctx.step_index < len(plan.steps):
    print(f"  Step {plan.steps[ctx.step_index].id} at tick {now_tick()}")
    result = executor.execute_step(ctx, budget_ticks=10)
    if result.value == "blocked_io":
        print("  Blocked on IO")
        break

print(f"Execution finished. Result cache: {ctx.result_cache}")
print(f"Process state: {processes[pid].state}")
'''

with open(PROJECT_ROOT / "test_phase3.py", "w") as f:
    f.write(test_phase3_py)

print("Phase 3 bootstrap complete.")
print("Created:")
print("  runtime/core/algorithm.py")
print("  runtime/core/executor.py")
print("Updated dashboard/terminal.py with simulate/run commands")
print("Created test_phase3.py")
print("\nRun verification:")
print("  python -m runtime.dashboard.terminal simulate '{\"steps\":{\"s1\":{\"call\":\"time.now_tick\",\"args\":{}}}}'")
print("  python test_phase3.py")
