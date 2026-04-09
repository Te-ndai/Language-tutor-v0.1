#!/usr/bin/env python3
"""
Phase 6 Bootstrap: UI & Audio Domains + Language Tutor Demo App
"""

import json
from pathlib import Path
import shutil

PROJECT_ROOT = Path(__file__).parent
RUNTIME_DIR = PROJECT_ROOT / "runtime"
REGISTRY_DIR = RUNTIME_DIR / "registry"
DOMAINS_DIR = RUNTIME_DIR / "domains"
UI_DIR = DOMAINS_DIR / "ui"
AUDIO_DIR = DOMAINS_DIR / "audio"
APPS_DIR = RUNTIME_DIR / "apps"
DEMO_APP_DIR = APPS_DIR / "language_tutor"

# Create directories
for d in [UI_DIR, AUDIO_DIR, DEMO_APP_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# 1. UI Adapter (Tkinter)
# ----------------------------------------------------------------------
ui_adapter_py = '''"""
UI Adapter using Tkinter (built-in).
Runs in separate thread, sends events to kernel via proc.send.
"""

import tkinter as tk
import threading
import queue
from typing import Dict, Any, Optional, Callable

from runtime.kernel import send, spawn, now_tick

_ui_process_pid: Optional[int] = None
_root: Optional[tk.Tk] = None
_canvas: Optional[tk.Canvas] = None
_event_queue = queue.Queue()
_subscribers: Dict[str, Callable] = {}

def start_ui():
    """Start Tkinter main loop in a separate thread."""
    global _root, _canvas
    _root = tk.Tk()
    _root.title("Language Learner OS")
    _root.geometry("800x600")
    _canvas = tk.Canvas(_root, bg="white")
    _canvas.pack(fill=tk.BOTH, expand=True)

    # Input field and button
    input_frame = tk.Frame(_root)
    input_frame.pack(side=tk.BOTTOM, fill=tk.X)
    entry = tk.Entry(input_frame, font=("Arial", 14))
    entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=5)
    entry.bind("<Return>", lambda e: send_text(entry.get()))
    send_btn = tk.Button(input_frame, text="Send", command=lambda: send_text(entry.get()))
    send_btn.pack(side=tk.RIGHT, padx=5)

    # Display area for system messages
    text_display = tk.Text(_root, height=10, state=tk.DISABLED)
    text_display.pack(side=tk.BOTTOM, fill=tk.X)

    # Process pending kernel events periodically
    def poll_kernel():
        while not _event_queue.empty():
            event = _event_queue.get()
            _handle_kernel_event(event)
        _root.after(50, poll_kernel)

    _root.after(100, poll_kernel)
    _root.mainloop()

def _handle_kernel_event(event: Dict[str, Any]):
    """Process events sent from kernel to UI process."""
    etype = event.get("type")
    if etype == "render":
        draw_list = event.get("draw_list", [])
        _draw(draw_list)
    elif etype == "clarify":
        prompt = event.get("prompt", "?")
        # Simple popup for confirmation
        import tkinter.messagebox as mb
        response = mb.askyesno("Clarification", prompt)
        # Send response back to kernel
        response_event = {
            "type": "clarify_response",
            "handle": event.get("handle"),
            "response": "yes" if response else "no"
        }
        send(_ui_process_pid, response_event)

def _draw(draw_list):
    """Execute drawing commands on canvas."""
    global _canvas
    if _canvas is None:
        return
    _canvas.delete("all")
    for cmd in draw_list:
        if cmd.get("cmd") == "rect":
            rect = cmd["rect"]
            color = cmd.get("color", {})
            fill = f"#{color.get('r',0):02x}{color.get('g',0):02x}{color.get('b',0):02x}"
            _canvas.create_rectangle(
                rect["x"], rect["y"], rect["x"]+rect["w"], rect["y"]+rect["h"],
                fill=fill, outline=""
            )
        elif cmd.get("cmd") == "text":
            pos = cmd["pos"]
            text = cmd["text"]
            color = cmd.get("color", {"r":0,"g":0,"b":0})
            fill = f"#{color['r']:02x}{color['g']:02x}{color['b']:02x}"
            _canvas.create_text(pos["x"], pos["y"], text=text, fill=fill, anchor="nw")

def send_text(text: str):
    """Send user input to the learner process."""
    global _ui_process_pid
    if _ui_process_pid is not None:
        event = {"type": "text_input", "payload": text}
        send(_ui_process_pid, event)

def register_ui_process(pid: int):
    global _ui_process_pid
    _ui_process_pid = pid

def send_to_ui(event: Dict[str, Any]):
    """Kernel calls this to deliver events to UI."""
    _event_queue.put(event)

# Start UI thread when module is imported
_ui_thread = threading.Thread(target=start_ui, daemon=True)
_ui_thread.start()
'''

with open(UI_DIR / "adapter.py", "w") as f:
    f.write(ui_adapter_py)

# ----------------------------------------------------------------------
# 2. UI Commands (registered as IO_ASYNC)
# ----------------------------------------------------------------------
ui_commands_py = '''"""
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
'''

with open(UI_DIR / "commands.py", "w") as f:
    f.write(ui_commands_py)

# ----------------------------------------------------------------------
# 3. Audio Adapter (stub beep)
# ----------------------------------------------------------------------
audio_adapter_py = '''"""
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
'''

with open(AUDIO_DIR / "adapter.py", "w") as f:
    f.write(audio_adapter_py)

# ----------------------------------------------------------------------
# 4. Audio Commands
# ----------------------------------------------------------------------
audio_commands_py = '''"""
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
'''

with open(AUDIO_DIR / "commands.py", "w") as f:
    f.write(audio_commands_py)

# ----------------------------------------------------------------------
# 5. Update commands.json with UI and Audio commands
# ----------------------------------------------------------------------
commands_path = REGISTRY_DIR / "commands.json"
with open(commands_path, "r") as f:
    commands = json.load(f)

commands.update({
    "ui.window.open": {
        "description": "Open a window",
        "effect": "IO_ASYNC",
        "inputs": {"title": "String", "width": "Int", "height": "Int"},
        "output": "Unit@1.0.0"
    },
    "ui.window.render": {
        "description": "Render draw list",
        "effect": "IO_ASYNC",
        "inputs": {"draw_list": "DrawList"},
        "output": "Unit@1.0.0"
    },
    "ui.window.subscribe": {
        "description": "Subscribe to UI events",
        "effect": "IO_ASYNC",
        "inputs": {"event_type": "String"},
        "output": "Unit@1.0.0"
    },
    "ui.window.close": {
        "description": "Close window",
        "effect": "IO_ASYNC",
        "inputs": {},
        "output": "Unit@1.0.0"
    },
    "audio.play_tone": {
        "description": "Play a tone asynchronously",
        "effect": "IO_ASYNC",
        "inputs": {"frequency": "Int", "duration_ms": "Int"},
        "output": "Handle"
    },
    "audio.stop": {
        "description": "Stop tone playback",
        "effect": "IO_ASYNC",
        "inputs": {"handle": "Handle"},
        "output": "Unit@1.0.0"
    }
})

with open(commands_path, "w") as f:
    json.dump(commands, f, indent=2)

# ----------------------------------------------------------------------
# 6. Update implementations.json
# ----------------------------------------------------------------------
impl_path = REGISTRY_DIR / "implementations.json"
with open(impl_path, "r") as f:
    impls = json.load(f)

impls.update({
    "ui.window.open": {
        "module": "runtime.domains.ui.commands",
        "function": "window_open"
    },
    "ui.window.render": {
        "module": "runtime.domains.ui.commands",
        "function": "window_render"
    },
    "ui.window.subscribe": {
        "module": "runtime.domains.ui.commands",
        "function": "window_subscribe"
    },
    "ui.window.close": {
        "module": "runtime.domains.ui.commands",
        "function": "window_close"
    },
    "audio.play_tone": {
        "module": "runtime.domains.audio.commands",
        "function": "play_tone"
    },
    "audio.stop": {
        "module": "runtime.domains.audio.commands",
        "function": "stop"
    }
})

with open(impl_path, "w") as f:
    json.dump(impls, f, indent=2)

# ----------------------------------------------------------------------
# 7. Update domains.json
# ----------------------------------------------------------------------
domains_path = REGISTRY_DIR / "domains.json"
with open(domains_path, "r") as f:
    domains = json.load(f)

domains["ui"] = {
    "version": "1.0.0",
    "commands": ["ui.window.open", "ui.window.render", "ui.window.subscribe", "ui.window.close"]
}
domains["audio"] = {
    "version": "1.0.0",
    "commands": ["audio.play_tone", "audio.stop"]
}

with open(domains_path, "w") as f:
    json.dump(domains, f, indent=2)

# ----------------------------------------------------------------------
# 8. Update executor to support UI and Audio commands
# ----------------------------------------------------------------------
executor_path = RUNTIME_DIR / "core" / "executor.py"
content = executor_path.read_text()

# Add imports
if "from runtime.domains.ui import commands as ui_commands" not in content:
    content = content.replace(
        "from runtime.dos.nlp.impl import tokenize, parse, hypothesis, validate",
        "from runtime.dos.nlp.impl import tokenize, parse, hypothesis, validate\nfrom runtime.domains.ui import commands as ui_commands\nfrom runtime.domains.audio import commands as audio_commands"
    )

# Add command handling
if "elif call == \"ui.window.open\":" not in content:
    invoke_start = content.find("def _invoke_command")
    if invoke_start != -1:
        insert_point = content.find("else:", invoke_start)
        new_cases = '''        elif call == "ui.window.open":
            return ui_commands.window_open(args["title"], args["width"], args["height"])
        elif call == "ui.window.render":
            return ui_commands.window_render(args["draw_list"])
        elif call == "ui.window.subscribe":
            return ui_commands.window_subscribe(args["event_type"])
        elif call == "ui.window.close":
            return ui_commands.window_close()
        elif call == "audio.play_tone":
            return audio_commands.play_tone(args["frequency"], args["duration_ms"])
        elif call == "audio.stop":
            return audio_commands.stop(args["handle"])
        e'''
        content = content[:insert_point] + new_cases + content[insert_point+1:]

executor_path.write_text(content)

# ----------------------------------------------------------------------
# 9. Create Demo App: Language Tutor
# ----------------------------------------------------------------------
# app.contract.json
contract = {
    "app_id": "language_tutor",
    "version": "1.0.0",
    "display_name": "Language Tutor",
    "description": "Teaches words using deterministic NLP",
    "entry_chain": "handle_input",
    "required_capabilities": ["lexicon", "nlp", "ui"],
    "ui_main": "app.ui"
}
with open(DEMO_APP_DIR / "app.contract.json", "w") as f:
    json.dump(contract, f, indent=2)

# app.start
start_py = '''"""
Startup script for Language Tutor app.
Spawns the learner process and registers UI.
"""

from runtime.kernel import spawn, send
from runtime.domains.ui.adapter import register_ui_process

def start():
    # Spawn learner process
    learner_pid = spawn(app_id="language_tutor", entry_chain="handle_input")
    # Register UI process ID (for demo, we use learner_pid as UI target)
    register_ui_process(learner_pid)
    print(f"Language Tutor started. Learner PID: {learner_pid}")
    return learner_pid
'''
with open(DEMO_APP_DIR / "app.start", "w") as f:
    f.write(start_py)

# app.logic
logic_py = '''"""
Language Tutor logic chains.
"""

def handle_input_chain():
    """Chain that processes user text input."""
    return {
        "steps": {
            "s1": {"call": "nlp.tokenize", "args": {"utterance": "$input.payload"}},
            "s2": {"call": "nlp.parse", "args": {"tokens": "$s1", "language": "english"}},
            "s3": {"call": "lexicon.lookup", "args": {"word": "$s2.object"}},
            "s4": {
                "call": "nlp.hypothesis.generate",
                "args": {"utterance": "$input.payload", "parse_tree": "$s2", "seed": 42},
                "after": ["s3"]
            },
            # ... more steps for validation and teach
        }
    }
'''
with open(DEMO_APP_DIR / "app.logic", "w") as f:
    f.write(logic_py)

# app.ui
ui_py = '''"""
UI mapping for Language Tutor.
"""

def on_text_input(text: str):
    """Return chain to execute."""
    return {
        "chain": "handle_input",
        "args": {"input": {"type": "text_input", "payload": text}}
    }
'''
with open(DEMO_APP_DIR / "app.ui", "w") as f:
    f.write(ui_py)

# ----------------------------------------------------------------------
# 10. Update apps.json registry
# ----------------------------------------------------------------------
apps_path = REGISTRY_DIR / "apps.json"
with open(apps_path, "r") as f:
    apps = json.load(f)

apps["language_tutor"] = {
    "path": "runtime/apps/language_tutor",
    "contract": "app.contract.json",
    "start": "app.start",
    "logic": "app.logic",
    "ui": "app.ui"
}

with open(apps_path, "w") as f:
    json.dump(apps, f, indent=2)

# ----------------------------------------------------------------------
# 11. Dashboard run command for apps
# ----------------------------------------------------------------------
dashboard_path = RUNTIME_DIR / "dashboard" / "terminal.py"
content = dashboard_path.read_text()

# Add run_app function if not present
if "def cmd_run_app" not in content:
    run_app_func = '''
def cmd_run_app(app_id: str):
    """Run a registered app."""
    from runtime.registry import loader
    apps = loader.load_apps()
    if app_id not in apps:
        print(f"Unknown app: {app_id}")
        return
    app_info = apps[app_id]
    start_path = PROJECT_ROOT / app_info["path"] / app_info["start"]
    import importlib.util
    spec = importlib.util.spec_from_file_location("app_start", start_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pid = module.start()
    print(f"App {app_id} started with PID {pid}")

'''
    # Insert after existing cmd_run
    insert_pos = content.find("def cmd_run(")
    if insert_pos == -1:
        insert_pos = content.find("if __name__")
    content = content[:insert_pos] + run_app_func + content[insert_pos:]

    # Update command dispatch
    content = content.replace(
        'elif cmd == "run":',
        'elif cmd == "run_app":\n        if len(sys.argv) < 3:\n            print("Usage: run_app <app_id>")\n            return\n        cmd_run_app(sys.argv[2])\n    elif cmd == "run":'
    )
    content = content.replace(
        'print("Commands: types, commands, validate, simulate <chain-json>, run <chain-json>")',
        'print("Commands: types, commands, validate, simulate <chain-json>, run <chain-json>, run_app <app_id>")'
    )

    dashboard_path.write_text(content)

# Also add loader function for apps
loader_path = REGISTRY_DIR / "loader.py"
lcontent = loader_path.read_text()
if "def load_apps" not in lcontent:
    load_apps = '''
def load_apps() -> Dict[str, Any]:
    if 'apps' not in _cache:
        _cache['apps'] = _load_json('apps.json')
    return _cache['apps']
'''
    lcontent = lcontent.replace("def load_implementations():", load_apps + "\ndef load_implementations():")
    loader_path.write_text(lcontent)

print("Phase 6 bootstrap complete.")
print("UI and Audio domains created.")
print("Demo app 'language_tutor' registered.")
print("\nTo run the demo (requires Tkinter):")
print("  python -m runtime.dashboard.terminal run_app language_tutor")
print("\nNote: Tkinter must be installed (`sudo apt install python3-tk`).")
print("Audio will print 'BEEP' to console.")
