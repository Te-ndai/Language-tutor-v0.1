import json
import hashlib
from pathlib import Path

JOURNAL_PATH = Path(__file__).parent / "events.log"
STATE_PATH = Path(__file__).parent / "last_hash"   # Stores hash of last event

def _compute_hash(prev_hash: str, event: dict) -> str:
    """Compute SHA256 of previous hash + serialized event."""
    event_str = json.dumps(event, sort_keys=True)
    combined = prev_hash + event_str
    return hashlib.sha256(combined.encode()).hexdigest()

def append_event(event: dict):
    """Append event to journal with hash chaining."""
    # Read previous hash or use genesis hash
    if STATE_PATH.exists():
        prev_hash = STATE_PATH.read_text().strip()
    else:
        prev_hash = "0" * 64   # Genesis hash (all zeros)

    # Compute new hash for this event
    event_hash = _compute_hash(prev_hash, event)
    event["__hash"] = event_hash

    # Append to journal
    with open(JOURNAL_PATH, "a") as f:
        f.write(json.dumps(event) + "\n")

    # Store new hash for next event
    STATE_PATH.write_text(event_hash)

def verify_chain() -> bool:
    """Verify the entire journal hash chain. Returns True if valid."""
    if not JOURNAL_PATH.exists():
        return True

    expected_hash = "0" * 64
    with open(JOURNAL_PATH, "r") as f:
        for line in f:
            event = json.loads(line.strip())
            stored_hash = event.get("__hash")
            if stored_hash is None:
                return False   # Missing hash field
            computed = _compute_hash(expected_hash, {k: v for k, v in event.items() if k != "__hash"})
            if computed != stored_hash:
                return False
            expected_hash = stored_hash
    return True

def replay():
    """Generator that yields events from journal (including hashes)."""
    if JOURNAL_PATH.exists():
        with open(JOURNAL_PATH, "r") as f:
            for line in f:
                yield json.loads(line.strip())
