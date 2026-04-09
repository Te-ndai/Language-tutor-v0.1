"""
Audio Adapter – stub that prints "BEEP" for demo.
In a real system, would use simpleaudio or winsound.
"""

import threading
import time

def play_tone(frequency: int, duration_ms: int) -> str:
    """Start async tone playback, return handle."""
    import uuid
    handle = str(uuid.uuid4())
    def _play():
        print(f"BEEP ({frequency}Hz, {duration_ms}ms)")
        time.sleep(duration_ms / 1000.0)
        # In real impl, would signal completion via kernel
    threading.Thread(target=_play, daemon=True).start()
    return handle

def stop(handle: str) -> None:
    """Stub."""
    pass

def close() -> None:
    """Stub."""
    pass
