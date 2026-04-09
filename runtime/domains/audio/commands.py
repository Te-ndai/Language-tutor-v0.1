"""
Audio Commands – IO_ASYNC.
"""

from .adapter import play_tone as adapter_play, stop as adapter_stop

def play_tone(frequency: int, duration_ms: int) -> str:
    """Start async tone playback, returns handle."""
    return adapter_play(frequency, duration_ms)

def stop(handle: str) -> None:
    adapter_stop(handle)

def close() -> None:
    pass
