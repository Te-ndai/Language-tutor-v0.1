"""
Startup script for Language Tutor app.
"""

from runtime.kernel import spawn, send, processes
from runtime.domains.ui.adapter import register_ui_process, start_ui
import threading
import time

def start():
    # Ensure UI thread is running
    ui_thread = threading.Thread(target=start_ui, daemon=True)
    ui_thread.start()
    time.sleep(0.5)  # Give UI time to init
    
    # Spawn learner process with its main function
    # We need to inject the process body; for now, we'll manually set it up
    pid = spawn(app_id="language_tutor", entry_chain="learner_main")
    register_ui_process(pid)
    
    # Manually set the process's target function (hack for v1)
    from runtime.apps.language_tutor.process_body import learner_main
    import threading
    learner_thread = threading.Thread(target=learner_main, daemon=True)
    learner_thread.start()
    
    print(f"Language Tutor started. Learner PID: {pid}")
    return pid
