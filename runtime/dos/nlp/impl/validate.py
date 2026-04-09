"""
Hypothesis validation – IO_ASYNC.
Sends a UI prompt and waits for user response via mailbox.
"""

from typing import Dict, Any, Optional
from runtime.kernel import now_tick, self as proc_self, send, sleep_ticks

# Store pending validations: handle -> (pid, callback info)
_pending = {}

def validate(hypothesis: Dict[str, Any], user_feedback: Optional[Dict[str, Any]] = None) -> Any:
    """
    Split-phase validation.
    First call: user_feedback=None -> sends UI prompt, returns handle, process blocks.
    Second call: user_feedback provided -> returns validated confidence.
    """
    if user_feedback is None:
        # Phase 1: initiate async prompt
        import uuid
        handle = str(uuid.uuid4())
        pid = proc_self()
        # Construct UI event
        ui_event = {
            "type": "clarify",
            "prompt": f"Did you mean: '{hypothesis['definition']}'?",
            "handle": handle,
            "hypothesis": hypothesis
        }
        # Send to UI process (pid 1 or known UI pid)
        # For demo, we'll send to a special UI mailbox (pid 1)
        send(1, ui_event)
        _pending[handle] = {"pid": pid, "hypothesis": hypothesis}
        return handle
    else:
        # Phase 2: user response received
        # user_feedback contains {"handle": "...", "response": "yes/no"}
        handle = user_feedback.get("handle")
        if handle in _pending:
            # Process response
            response = user_feedback.get("response", "no").lower()
            confidence = 1.0 if response == "yes" else 0.0
            del _pending[handle]
            return confidence
        return 0.0
