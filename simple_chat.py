#!/usr/bin/env python3
"""
Simplified Conversation Agent – bypasses kernel, directly uses Gemma + lexicon.
"""

import tkinter as tk
from tkinter import scrolledtext
import threading
import sys
sys.path.insert(0, '.')

from runtime.dos.knowledge_hub.impl import lexicon
from runtime.dos.nlp.impl import tokenize, parse, extract_correction
from runtime.adapters.gemma_adapter import generate

# Initialize lexicon from journal (if any)
lexicon._initialized = False
lexicon._rebuild_from_journal()

def build_prompt(user_message, known_facts):
    prompt = f"You are a helpful AI. You know these facts: {known_facts}. User says: {user_message}. Respond naturally, but if you are unsure about any word or fact, say 'I think...' and end with 'Please correct me if I am wrong.'"
    return prompt

def handle_message(user_text, display_callback):
    # Tokenize and parse
    tokens = tokenize.tokenize(user_text)
    tree = parse.parse(tokens)
    
    # Extract word if present
    word = tree.get("object") or (tree.get("word") if tree.get("intent") == "define" else None)
    known_facts = {}
    if word:
        entry = lexicon.lookup(word)
        if entry and entry["meanings"]:
            known_facts[word] = entry["meanings"][0]["definition"]
    
    # Build prompt
    prompt = build_prompt(user_text, known_facts)
    # Generate response (async in thread)
    def generate_response():
        response = generate(prompt, max_tokens=150, temperature=0.7)
        confidence = 1.0 if word and known_facts else 0.5
        source = "journal" if confidence == 1.0 else "gemma"
        display_callback(response, confidence, source)
    threading.Thread(target=generate_response, daemon=True).start()

# UI
root = tk.Tk()
root.title("Conversation Agent (v0.2 Demo)")
root.geometry("700x500")

text_area = scrolledtext.ScrolledText(root, wrap=tk.WORD)
text_area.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
text_area.insert(tk.END, "Welcome! Type a message. Gemma will respond.\n")
text_area.configure(state='disabled')

entry = tk.Entry(root, font=("Arial", 12))
entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=5)
entry.focus_set()

def send_message():
    user_text = entry.get().strip()
    if not user_text:
        return
    entry.delete(0, tk.END)
    text_area.configure(state='normal')
    text_area.insert(tk.END, f"You: {user_text}\n")
    text_area.see(tk.END)
    text_area.configure(state='disabled')
    
    def display_response(response, confidence, source):
        text_area.configure(state='normal')
        badge = "[KNOWN]" if source == "journal" else "[INFERRED]"
        tag = "known" if source == "journal" else "inferred"
        text_area.insert(tk.END, f"{badge} {response}\n", tag)
        if source != "journal":
            text_area.insert(tk.END, "[Correct this] ", "correct")
            # Store response for correction
            text_area.insert(tk.END, "\n\n")
            text_area.tag_bind("correct", "<Button-1>", lambda e: prompt_correction(response))
        text_area.see(tk.END)
        text_area.configure(state='disabled')
    
    handle_message(user_text, display_response)

def prompt_correction(original_response):
    win = tk.Toplevel(root)
    win.title("Provide Correction")
    tk.Label(win, text="What is the correct information?").pack(padx=10, pady=5)
    entry_corr = tk.Entry(win, width=60)
    entry_corr.pack(padx=10, pady=5)
    def submit():
        correction = entry_corr.get().strip()
        if correction:
            # Extract word and definition from correction
            result = extract_correction.extract_correction(correction, original_response)
            if result.get("word"):
                lexicon.add(result["word"], result["meaning"], source="user_correction")
                text_area.configure(state='normal')
                text_area.insert(tk.END, f"✅ Learned: {result['word']} = {result['meaning']['definition']}\n")
                text_area.configure(state='disabled')
        win.destroy()
    tk.Button(win, text="Submit", command=submit).pack(pady=5)

entry.bind("<Return>", lambda e: send_message())
send_btn = tk.Button(root, text="Send", command=send_message)
send_btn.pack(side=tk.RIGHT, padx=5)

# Configure text tags
text_area.tag_config("known", foreground="green")
text_area.tag_config("inferred", foreground="orange")
text_area.tag_config("correct", foreground="blue", underline=True)

root.mainloop()
