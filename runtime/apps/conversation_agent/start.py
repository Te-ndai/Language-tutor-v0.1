"""
Start conversation agent process and register with UI.
"""

from runtime.kernel import spawn
from runtime.domains.ui.adapter import register_ui_process

def start():
    pid = spawn(app_id="conversation_agent", entry_chain="handle_user_message")
    register_ui_process(pid)
    print(f"Conversation Agent started. PID: {pid}")
    return pid
