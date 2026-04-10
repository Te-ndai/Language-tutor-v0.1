"""
Chat UI with confidence badges and correction button.
No top-level kernel imports to avoid circular dependency.
"""

import tkinter as tk
from tkinter import scrolledtext
import queue
import threading
from typing import Dict, Any, Optional

_root = None
_text_display = None
_entry = None
_ui_process_pid = None
_event_queue = queue.Queue()

def send_to_ui(event):
    """Send event from kernel to UI thread."""
    _event_queue.put(event)

def register_ui_process(pid: int):
    global _ui_process_pid
    _ui_process_pid = pid

def display_response(text: str, confidence: float, source: str):
    """Display system response with confidence badge."""
    global _text_display
    if _text_display is None:
        return
    badge = "[KNOWN]" if source == "journal" else "[INFERRED]"
    color = "green" if source == "journal" else "orange"
    _text_display.configure(state='normal')
    _text_display.insert(tk.END, f"{badge} ", color)
    _text_display.insert(tk.END, f"{text}\n")
    if source != "journal":
        _text_display.insert(tk.END, "[Correct this] ", "correct_link")
        _text_display.insert(tk.END, "\n\n")
        _text_display.tag_bind("correct_link", "<Button-1>", lambda e: _prompt_correction(text))
    _text_display.see(tk.END)
    _text_display.configure(state='disabled')

def _prompt_correction(original_response: str):
    """Ask user for correction and send to auto_learn chain."""
    from runtime.kernel import send  # import inside to avoid circular
    global _ui_process_pid, _root
    if _root is None:
        return
    correction_window = tk.Toplevel(_root)
    correction_window.title("Provide Correction")
    tk.Label(correction_window, text="What is the correct information?").pack(padx=10, pady=5)
    entry = tk.Entry(correction_window, width=60)
    entry.pack(padx=10, pady=5)
    def submit():
        correction = entry.get().strip()
        if correction and _ui_process_pid:
            send(_ui_process_pid, {
                "type": "correction",
                "original_response": original_response,
                "correction_text": correction
            })
        correction_window.destroy()
    tk.Button(correction_window, text="Submit", command=submit).pack(pady=5)

def setup_ui(kernel_tick_callback):
    global _root, _text_display, _entry
    _root = tk.Tk()
    _root.title("Conversation Agent (v0.2)")
    _root.geometry("800x600")

    _text_display = scrolledtext.ScrolledText(_root, height=20, wrap=tk.WORD)
    _text_display.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)
    _text_display.insert(tk.END, "Welcome! Chat with Gemma – I'll learn from your corrections.\n\n")
    _text_display.configure(state='disabled')

    input_frame = tk.Frame(_root)
    input_frame.pack(side=tk.BOTTOM, fill=tk.X)
    _entry = tk.Entry(input_frame, font=("Arial", 12))
    _entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=5)
    _entry.focus_set()

    send_btn = tk.Button(input_frame, text="Send", command=lambda: _send_message())
    send_btn.pack(side=tk.RIGHT, padx=5)
    _entry.bind("<Return>", lambda e: _send_message())

    def tick():
        kernel_tick_callback()
        # Process UI events from kernel
        while not _event_queue.empty():
            event = _event_queue.get()
            if event.get('type') == 'display_text':
                display_response(event.get('text', ''), event.get('confidence', 0.5), event.get('source', 'gemma'))
        _root.after(50, tick)

    _root.after(100, tick)
    _root.mainloop()

def _send_message():
    from runtime.kernel import send  # import inside to avoid circular
    global _entry, _ui_process_pid
    text = _entry.get().strip()
    if not text:
        return
    _entry.delete(0, tk.END)
    if _ui_process_pid:
        send(_ui_process_pid, {"type": "text_input", "payload": text})
    # Also display user message locally
    _text_display.configure(state='normal')
    _text_display.insert(tk.END, f"You: {text}\n", "user")
    _text_display.configure(state='disabled')
    _text_display.see(tk.END)
