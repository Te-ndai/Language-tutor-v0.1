#!/usr/bin/env python3
"""
Run Conversation Agent (v0.2) – drives kernel ticks and UI.
"""

import sys
sys.path.insert(0, '.')

from runtime.domains.ui.adapter import setup_ui
from runtime.apps.conversation_agent.start import start
from runtime.kernel.event_loop import scheduler, processes, increment_tick, get_tick
from runtime.core.executor import Executor, ExecutionContext
from runtime.core.algorithm import parse_chain

# Start the conversation agent process
pid = start()
print(f"Conversation Agent PID: {pid}")

# Keep track of execution contexts for processes that are running chains
# For simplicity, we assume the conversation agent runs a chain when it receives a message
# Actually, the process should have its own executor. We'll simulate by checking mailbox each tick.

def kernel_tick():
    """Run one kernel tick: schedule a process, deliver messages, execute steps."""
    # Get next process to run (round-robin)
    next_pid = scheduler.next()
    if next_pid is None:
        return
    proc = processes[next_pid]
    # If process has a mailbox, we need to trigger its chain execution.
    # For now, we just pop messages and manually invoke the chain.
    if proc.mailbox:
        msg = proc.mailbox.pop(0)
        if msg.get("type") == "text_input":
            # Execute the handle_user_message chain
            from runtime.apps.conversation_agent.app.logic import handle_user_message_chain
            chain_src = handle_user_message_chain()
            plan = parse_chain(chain_src)
            # Replace $input.payload with actual message text
            # We need to resolve args before execution
            ctx = ExecutionContext(pid=next_pid, plan=plan)
            # Override input in result_cache
            ctx.result_cache["input"] = {"payload": msg["payload"]}
            executor = Executor()
            # Run steps
            while ctx.step_index < len(plan.steps):
                result = executor.execute_step(ctx, budget_ticks=10)
                if result.value == "blocked_io":
                    print(f"Step blocked on IO at tick {get_tick()}")
                    break
            # The response should have been sent to UI via ui.display_text
        elif msg.get("type") == "correction":
            # Execute auto_learn chain
            from runtime.apps.conversation_agent.app.logic import auto_learn_chain
            chain_src = auto_learn_chain()
            plan = parse_chain(chain_src)
            ctx = ExecutionContext(pid=next_pid, plan=plan)
            ctx.result_cache["correction_text"] = msg["correction_text"]
            ctx.result_cache["original_response"] = msg["original_response"]
            executor = Executor()
            while ctx.step_index < len(plan.steps):
                result = executor.execute_step(ctx, budget_ticks=10)
                if result.value == "blocked_io":
                    break
    increment_tick()

# Start UI (blocks, calls kernel_tick periodically)
setup_ui(kernel_tick)
