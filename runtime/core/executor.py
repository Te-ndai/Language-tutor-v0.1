"""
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
from runtime.dos.knowledge_hub.impl import lexicon
from runtime.dos.nlp.impl import tokenize, parse, hypothesis, validate
from runtime.domains.ui import commands as ui_commands
from runtime.domains.audio import commands as audio_commands
from runtime.journal import append_event

_io_results = {}

def deliver_io_result(handle, result):
    _io_results[handle] = result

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
                if ctx.async_handle in self.io_pending:
                    # still waiting
                    if ctx.async_handle in _io_results:
                        result = _io_results.pop(ctx.async_handle)
                        self._io_complete(ctx, step, result)
                        return StepResult.COMPLETED
                    return StepResult.BLOCKED_IO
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
        elif call == "lexicon.lookup":
            return lexicon.lookup(args["word"])
        elif call == "lexicon.add":
            lexicon.add(args["word"], args["meaning"], args.get("source", "user"))
            return None
        elif call == "concept.link":
            lexicon.link(args["concept_a"], args["concept_b"])
            return None
        elif call == "knowledge.resolve":
            return lexicon.resolve(args["phrase"])
        elif call == "nlp.tokenize":
            return tokenize.tokenize(args["utterance"])
        elif call == "nlp.parse":
            return parse.parse(args["tokens"], args.get("language", "english"))
        elif call == "nlp.hypothesis.generate":
            return hypothesis.generate(args["utterance"], args["parse_tree"], args["seed"])
        elif call == "nlp.hypothesis.validate":
            return validate.validate(args["hypothesis"], args.get("user_feedback"))
        elif call == "ui.window.open":
            return ui_commands.window_open(args["title"], args["width"], args["height"])
        elif call == "ui.window.render":
            return ui_commands.window_render(args["draw_list"])
        elif call == "ui.window.subscribe":
            return ui_commands.window_subscribe(args["event_type"])
        elif call == "ui.window.close":
            return ui_commands.window_close()
        elif call == "audio.play_tone":
            return audio_commands.play_tone(args["frequency"], args["duration_ms"])
        elif call == "string.template":
            from runtime.core.string_utils import template
            return template(args["template"], args["variables"])
        elif call == "ui.display_text":
            from runtime.domains.ui.commands import display_text
            return display_text(args["text"], args["confidence"], args["source"])
        elif call == "audio.stop":
            return audio_commands.stop(args["handle"])
        elif call == "gemma.generate":
            from runtime.domains.gemma.commands import generate
            return generate(args["prompt"], args.get("max_tokens", 150), args.get("temperature", 0.7))
        elif call == "nlp.extract_correction":
            from runtime.dos.nlp.impl.extract_correction import extract_correction
            return extract_correction(args["user_message"], args.get("original_claim", ""))
        else:
            # Placeholder for future commands
            print(f"Warning: unimplemented command {call}")
            return None

    def _start_async(self, call: str, args: Dict[str, Any]) -> str:
        """Start async operation, return a handle."""
        import uuid
        handle = str(uuid.uuid4())
        if call == "time.sleep_ticks":
            # Simulate async: schedule completion after some ticks
            self.io_pending[handle] = None
        elif call == "gemma.generate":
            # Already async, just return handle (result will be delivered via deliver_io_result)
            pass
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
