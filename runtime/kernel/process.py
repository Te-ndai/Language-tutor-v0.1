from dataclasses import dataclass, field
from typing import List, Dict, Any

@dataclass
class Process:
    pid: int
    entry_chain: str
    app_id: str = ""
    capability_grant: str = ""
    state: str = "READY"          # READY, RUNNING, BLOCKED
    mailbox: List[Dict[str, Any]] = field(default_factory=list)
    budget_remaining: int = 10
    wake_tick: int = 0            # Tick when BLOCKED process can resume
