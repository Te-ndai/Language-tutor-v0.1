import tkinter as tk
from tkinter import scrolledtext

_root = None
_canvas = None
_text_display = None
_entry = None
_ui_process_pid = None

def setup_ui(kernel_tick_callback):
    global _root, _canvas, _text_display, _entry
    _root = tk.Tk()
    _root.title("Language Learner OS")
    _root.geometry("800x600")

    # Text display for system messages (read-only)
    _text_display = scrolledtext.ScrolledText(_root, height=15, wrap=tk.WORD)
    _text_display.pack(side=tk.BOTTOM, fill=tk.X, padx=5, pady=5)
    _text_display.insert(tk.END, "Welcome to Language Learner OS\n")
    _text_display.insert(tk.END, "Type 'teach <word> <definition>' or just '<word>'\n\n")
    _text_display.configure(state='disabled')  # Make read-only
    _text_display.see(tk.END)

    _canvas = tk.Canvas(_root, bg="white")
    _canvas.pack(fill=tk.BOTH, expand=True)

    input_frame = tk.Frame(_root)
    input_frame.pack(side=tk.BOTTOM, fill=tk.X)
    _entry = tk.Entry(input_frame, font=("Arial", 14))
    _entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=5)
    _entry.focus_set()  # Focus on input field

    def on_send():
        text = _entry.get()
        _entry.delete(0, tk.END)
        if text.strip():
            # Insert user input into display (temporarily enable)
            _text_display.configure(state='normal')
            _text_display.insert(tk.END, f"> {text}\n")
            _text_display.see(tk.END)
            _text_display.configure(state='disabled')
            if _ui_process_pid is not None:
                from runtime.kernel import send
                send(_ui_process_pid, {"type": "text_input", "payload": text})
        _entry.focus_set()  # Return focus to input

    _entry.bind("<Return>", lambda e: on_send())
    send_btn = tk.Button(input_frame, text="Send", command=on_send)
    send_btn.pack(side=tk.RIGHT, padx=5)

    def tick():
        kernel_tick_callback()
        _root.after(50, tick)

    _root.after(100, tick)
    _root.mainloop()

def register_ui_process(pid: int):
    global _ui_process_pid
    _ui_process_pid = pid

def display_message(msg: str):
    global _text_display
    if _text_display:
        _text_display.configure(state='normal')
        _text_display.insert(tk.END, f"{msg}\n")
        _text_display.see(tk.END)
        _text_display.configure(state='disabled')
