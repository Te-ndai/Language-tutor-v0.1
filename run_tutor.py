#!/usr/bin/env python3
import sys
sys.path.insert(0, '.')
from runtime.kernel import spawn, processes, event_loop
from runtime.domains.ui.adapter import setup_ui, register_ui_process, display_message
from runtime.dos.knowledge_hub.impl import lexicon
from runtime.dos.nlp.impl import tokenize, parse

def learner_process(pid):
    proc = processes[pid]
    while proc.mailbox:
        event = proc.mailbox.pop(0)
        if event.get("type") == "text_input":
            text = event.get("payload", "").strip()
            tokens = tokenize.tokenize(text)
            tree = parse.parse(tokens)
            
            if tree.get("type") == "command" and tree.get("verb") == "teach":
                word = tree["object"]
                definition = tree["definition"]
                lexicon.add(word, {"definition": definition, "confidence": 1.0}, source="user")
                msg = f"Learned: {word} = {definition}"
                print(f"[Learner] {msg}")
                display_message(f"📚 {msg}")
            elif tree.get("type") == "question" and tree.get("intent") == "define":
                word = tree["word"]
                entry = lexicon.lookup(word)
                if entry and entry["meanings"]:
                    meaning = entry["meanings"][0]["definition"]
                    msg = f"{word}: {meaning}"
                else:
                    msg = f"'{word}' not known."
                print(f"[Learner] {msg}")
                display_message(f"🔍 {msg}")
            else:
                # Fallback: if single word, show definition
                if len(tokens) == 1:
                    word = tokens[0]
                    entry = lexicon.lookup(word)
                    if entry and entry["meanings"]:
                        meaning = entry["meanings"][0]["definition"]
                        msg = f"{word}: {meaning}"
                    else:
                        msg = f"'{word}' not known."
                    print(f"[Learner] {msg}")
                    display_message(f"🔍 {msg}")
                else:
                    msg = "Command not recognized. Try 'teach <word> <definition>'"
                    print(f"[Learner] {msg}")
                    display_message(f"⚠️ {msg}")

event_loop.run_forever = lambda max_ticks=None: None
learner_pid = spawn(app_id="language_tutor", entry_chain="learner_main")
register_ui_process(learner_pid)
print(f"Learner PID: {learner_pid}")

def custom_tick():
    if event_loop.get_tick() < 1000:
        event_loop.increment_tick()
        for pid, proc in event_loop.processes.items():
            if proc.entry_chain == "learner_main":
                learner_process(pid)

setup_ui(custom_tick)
