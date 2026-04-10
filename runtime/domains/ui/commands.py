"""
UI Commands – IO_ASYNC.
"""

from typing import Dict, Any, List
from runtime.kernel import now_tick, self as proc_self
from .adapter import send_to_ui

def window_open(title: str, width: int, height: int) -> None:
    """Already handled by adapter startup; stub."""
    pass

def window_render(draw_list: List[Dict[str, Any]]) -> None:
    """Send render command to UI."""
    pid = proc_self()
    event = {"type": "render", "draw_list": draw_list}
    send_to_ui(event)

def window_subscribe(event_type: str) -> None:
    """Stub – UI events are always sent to registered process."""
    pass

def window_close() -> None:
    """Stub."""
    pass

def display_text(text: str, confidence: float, source: str) -> None:
    from .adapter import send_to_ui
    send_to_ui({"type": "display_text", "text": text, "confidence": confidence, "source": source})
