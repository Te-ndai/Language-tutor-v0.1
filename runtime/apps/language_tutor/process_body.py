"""Learner process main loop."""

from runtime.kernel import self as proc_self, processes, send, now_tick, sleep_ticks
from runtime.dos.knowledge_hub.impl import lexicon
from runtime.dos.nlp.impl import tokenize, parse

def learner_main():
    pid = proc_self()
    print(f"[Learner {pid}] Started")
    
    while True:
        proc = processes[pid]
        if proc.mailbox:
            event = proc.mailbox.pop(0)
            if event.get("type") == "text_input":
                text = event.get("payload", "")
                print(f"[Learner] Received: {text}")
                tokens = tokenize.tokenize(text)
                tree = parse.parse(tokens)
                if tree.get("type") == "command" and tree.get("verb") == "teach":
                    word = tree["object"]
                    definition = tree["definition"]
                    lexicon.add(word, {"definition": definition, "confidence": 1.0}, source="user")
                    print(f"[Learner] Learned: {word} = {definition}")
        sleep_ticks(1)
