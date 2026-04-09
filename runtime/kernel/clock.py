_tick = 0

def get_tick() -> int:
    global _tick
    return _tick

def increment_tick():
    global _tick
    _tick += 1
