from typing import Dict, List
from .process import Process

class RoundRobinScheduler:
    def __init__(self):
        self.ready_queue: List[int] = []   # list of PIDs

    def add_process(self, pid: int):
        self.ready_queue.append(pid)

    def next(self) -> int | None:
        if not self.ready_queue:
            return None
        pid = self.ready_queue.pop(0)
        self.ready_queue.append(pid)
        return pid
