import os
import tkinter as tk
from tkinter import scrolledtext
import threading
import requests
import sys
sys.path.insert(0, '.')
from runtime.dos.knowledge_hub.impl import lexicon
from runtime.dos.nlp.impl import tokenize, parse, extract_correction

API_KEY = os.environ.get("GROQ_API_KEY", "")

def generate(prompt):
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    data = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 150,
        "temperature": 0.7
    }
    try:
        r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=data, timeout=30)
        if r.status_code == 200:
            return r.json()["choices"][0]["message"]["content"]
        else:
            return f"API error ({r.status_code}): {r.text}"
    except Exception as e:
        return f"Request failed: {e}"

def handle_message(user_text, display_cb):
    tokens = tokenize.tokenize(user_text)
    tree = parse.parse(tokens)
    word = tree.get("object") or (tree.get("word") if tree.get("intent") == "define" else None)
    known = ""
    if word:
        entry = lexicon.lookup(word)
        if entry and entry["meanings"]:
            known = f"You know: {word} = {entry['meanings'][0]['definition']}. "
    prompt = f"{known}User asks: {user_text}. Respond naturally. If unsure, say 'I think...' and end with 'Please correct me if I am wrong.'"
    def run():
        response = generate(prompt)
        confidence = 1.0 if word and known else 0.5
        source = "journal" if confidence == 1.0 else "gemma"
        display_cb(response, confidence, source, word)
    threading.Thread(target=run, daemon=True).start()

# UI
root = tk.Tk()
root.title("Conversation Agent (Groq)")
text = scrolledtext.ScrolledText(root, wrap=tk.WORD)
text.pack(fill=tk.BOTH, expand=True)
entry = tk.Entry(root)
entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

def send():
    user = entry.get().strip()
    if not user:
        return
    entry.delete(0, tk.END)
    text.configure(state='normal')
    text.insert(tk.END, f"You: {user}\n")
    text.see(tk.END)
    text.configure(state='disabled')
    def display(resp, conf, src, word):
        text.configure(state='normal')
        badge = "[KNOWN]" if src == "journal" else "[INFERRED]"
        color = "green" if src == "journal" else "orange"
        text.insert(tk.END, f"{badge} {resp}\n", color)
        if src != "journal":
            # Store the word and response for correction
            text.insert(tk.END, "[Correct this] ", "correct_link")
            text.insert(tk.END, "\n\n")
            # Bind with additional data
            text.tag_bind("correct_link", "<Button-1>", lambda e, w=word, r=resp: prompt_correction(w, r))
        text.see(tk.END)
        text.configure(state='disabled')
    handle_message(user, display)

def prompt_correction(word, original_response):
    win = tk.Toplevel(root)
    win.title("Provide Correction")
    tk.Label(win, text=f"Correct the information about '{word}':").pack(padx=10, pady=5)
    entry_corr = tk.Entry(win, width=60)
    entry_corr.pack(padx=10, pady=5)
    # Pre-fill with a pattern hint
    entry_corr.insert(0, f"Actually, {word} is ...")
    def submit():
        correction = entry_corr.get().strip()
        if correction:
            # Try to extract using nlp.extract_correction
            res = extract_correction.extract_correction(correction, original_response)
            if res.get("word"):
                # Add to lexicon
                lexicon.add(res["word"], res["meaning"], source="user_correction")
                text.configure(state='normal')
                text.insert(tk.END, f"✅ Learned: {res['word']} = {res['meaning']['definition']}\n")
                text.configure(state='disabled')
                print(f"[DEBUG] Added: {res['word']} -> {res['meaning']['definition']}")
            else:
                # Fallback: assume the word is the one from the query
                # Extract definition by removing "actually X is " prefix
                import re
                match = re.search(r"actually\s+\w+\s+is\s+(.+)", correction, re.IGNORECASE)
                if match:
                    definition = match.group(1).strip()
                    lexicon.add(word, {"definition": definition, "confidence": 1.0}, source="user_correction")
                    text.configure(state='normal')
                    text.insert(tk.END, f"✅ Learned (fallback): {word} = {definition}\n")
                    text.configure(state='disabled')
                    print(f"[DEBUG] Fallback added: {word} -> {definition}")
                else:
                    text.configure(state='normal')
                    text.insert(tk.END, f"❌ Could not extract correction. Please use format: 'Actually {word} is definition.'\n")
                    text.configure(state='disabled')
        win.destroy()
    tk.Button(win, text="Submit", command=submit).pack(pady=5)

entry.bind("<Return>", lambda e: send())
tk.Button(root, text="Send", command=send).pack(side=tk.RIGHT)

text.tag_config("green", foreground="green")
text.tag_config("orange", foreground="orange")
text.tag_config("correct_link", foreground="blue", underline=True)

root.mainloop()
