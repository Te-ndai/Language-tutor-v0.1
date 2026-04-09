#!/usr/bin/env python3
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
        "s3": {"call": "proc.spawn", "args": {"app_id": "test", "entry_chain": "test", "capability_grant": ""}, "after": ["s1"]}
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
