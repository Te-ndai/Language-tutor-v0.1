import sys
sys.path.insert(0, '.')
import threading
import time

from runtime.kernel import spawn, processes
from runtime.domains.ui.adapter import start_ui, register_ui_process
from runtime.apps.language_tutor.process_body import learner_main

# Start UI in background thread
ui_thread = threading.Thread(target=start_ui, daemon=True)
ui_thread.start()
time.sleep(1)  # Let UI initialize

# Create a learner process
pid = spawn(app_id="language_tutor", entry_chain="learner_main")
register_ui_process(pid)

# Start learner thread (simulating process execution)
learner_thread = threading.Thread(target=learner_main, daemon=True)
learner_thread.start()

print(f"Language Tutor running. Learner PID: {pid}")
print("Type 'teach <word> <definition>' in the UI window.")

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\nShutting down.")
