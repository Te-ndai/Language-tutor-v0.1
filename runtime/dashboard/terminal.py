#!/usr/bin/env python3
"""
Dashboard CLI for inspecting registry and system state.
"""

import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from runtime.registry import loader

def cmd_show_types():
    types = loader.load_types()
    for name, info in types.items():
        print(f"{name}: {info['description']}")

def cmd_show_commands():
    commands = loader.load_commands()
    for name, info in commands.items():
        print(f"{name} ({info['effect']}): {info['description']}")

def cmd_simulate(chain_json: str):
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
    from runtime.core.algorithm import parse_chain
    from runtime.core.executor import Executor, ExecutionContext
    from runtime.kernel import spawn, run_forever, processes, now_tick
    plan = parse_chain(chain_json)
    pid = spawn(entry_chain="chain:" + chain_json[:20])
    ctx = ExecutionContext(pid=pid, plan=plan)
    executor = Executor()
    while ctx.step_index < len(plan.steps):
        result = executor.execute_step(ctx, budget_ticks=10)
        if result.value == "blocked_io":
            print(f"Step blocked on IO at tick {now_tick()}")
            break
    print(f"Chain execution paused/completed. Process {pid} state: {processes[pid].state}")

def cmd_run_app(app_id: str):
    apps = loader.load_apps()
    if app_id not in apps:
        print(f"Unknown app: {app_id}")
        return
    app_info = apps[app_id]
    start_path = PROJECT_ROOT / app_info["path"] / app_info["start"]
    import importlib.util
    spec = importlib.util.spec_from_file_location("app_start", start_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pid = module.start()
    print(f"App {app_id} started with PID {pid}")

def main():
    if len(sys.argv) < 2:
        print("Usage: python -m runtime.dashboard.terminal <command>")
        print("Commands: types, commands, validate, simulate <chain-json>, run <chain-json>, run_app <app_id>")
        return
    cmd = sys.argv[1]
    if cmd == "types":
        cmd_show_types()
    elif cmd == "commands":
        cmd_show_commands()
    elif cmd == "validate":
        ok = loader.validate_all()
        print("Registry valid" if ok else "Registry invalid")
    elif cmd == "simulate":
        if len(sys.argv) < 3:
            print("Usage: simulate '{\"steps\":...}'")
            return
        cmd_simulate(sys.argv[2])
    elif cmd == "run":
        if len(sys.argv) < 3:
            print("Usage: run '{\"steps\":...}'")
            return
        cmd_run(sys.argv[2])
    elif cmd == "run_app":
        if len(sys.argv) < 3:
            print("Usage: run_app <app_id>")
            return
        cmd_run_app(sys.argv[2])
    else:
        print(f"Unknown command: {cmd}")

if __name__ == "__main__":
    main()
