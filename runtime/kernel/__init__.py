from .event_loop import spawn, send, run_forever, processes
from .clock import get_tick as now_tick

def self() -> int:
    # Stub – will be replaced when we track current process
    return 0

def sleep_ticks(n: int):
    # Stub – will block the current process later
    pass

__all__ = ["spawn", "send", "self", "now_tick", "sleep_ticks", "run_forever", "processes"]

from runtime.core.executor import deliver_io_result
