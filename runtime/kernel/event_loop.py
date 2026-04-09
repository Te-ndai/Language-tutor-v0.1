from .scheduler import RoundRobinScheduler
from .process import Process
from .clock import get_tick, increment_tick
from runtime.journal import append_event, verify_chain

# Global kernel state (simplified for v0)
processes: dict[int, Process] = {}
scheduler = RoundRobinScheduler()
_next_pid = 1

def spawn(app_id: str = "", entry_chain: str = "", capability_grant: str = "") -> int:
    global _next_pid
    pid = _next_pid
    _next_pid += 1
    proc = Process(pid=pid, entry_chain=entry_chain, app_id=app_id, capability_grant=capability_grant)
    processes[pid] = proc
    scheduler.add_process(pid)
    append_event({"type": "PROCESS_CREATED", "pid": pid, "entry": entry_chain, "app_id": app_id, "tick": get_tick()})
    return pid
def send(pid: int, event: dict):
    if pid in processes:
        processes[pid].mailbox.append(event)
        append_event({"type": "MESSAGE_SENT", "from": "kernel", "to": pid, "event": event, "tick": get_tick()})

def run_forever(max_ticks: int = 100):
    """Simple event loop with round-robin scheduling."""
    while get_tick() < max_ticks:
        pid = scheduler.next()
        if pid is None:
            break

        proc = processes[pid]
        proc.state = "RUNNING"
        append_event({"type": "SCHEDULED", "pid": pid, "tick": get_tick()})

        # Simulate process work: print its entry and any messages
        print(f"Tick {get_tick()}: Process {pid} running (entry: {proc.entry_chain})")
        while proc.mailbox:
            msg = proc.mailbox.pop(0)
            print(f"  Process {pid} received: {msg}")

        # Yield after budget (simulate by just finishing)
        proc.state = "READY"
        increment_tick()

def run_forever(max_ticks: int = 100):
    """Simple event loop with round-robin scheduling."""
    # Verify journal integrity before starting
    if not verify_chain():
        raise RuntimeError("Journal hash chain broken – system halted for safety.")
