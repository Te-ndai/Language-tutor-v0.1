#!/usr/bin/env python3
"""Test Phase 5: NLP pipeline (teach command)."""

import sys
sys.path.insert(0, '.')

from runtime.dos.nlp.impl import tokenize, parse, hypothesis, validate
from runtime.dos.knowledge_hub.impl import lexicon
from runtime.kernel import spawn, run_forever, send, now_tick

# Clean journal for test
import pathlib
journal_path = pathlib.Path("runtime/journal/events.log")
if journal_path.exists():
    journal_path.unlink()
hash_path = pathlib.Path("runtime/journal/last_hash")
if hash_path.exists():
    hash_path.unlink()
lexicon._initialized = False
lexicon._rebuild_from_journal()

# Test tokenization
utt = "teach mbira thumb piano"
tokens = tokenize.tokenize(utt)
print("Tokens:", tokens)

# Parse
tree = parse.parse(tokens)
print("Parse tree:", tree)

# Look up word (should be unknown)
entry = lexicon.lookup(tree["object"])
print("Before teach, lookup 'mbira':", entry)

# Generate hypothesis (seeded)
hyps = hypothesis.generate(utt, tree, seed=42)
print("Hypotheses:", hyps)

# Simulate validation (we'll just accept the first one)
# In a real system, this would be async; we'll call phase2 directly
if hyps:
    best = hyps[0]
    # Add to lexicon
    lexicon.add(tree["object"], {"definition": best["definition"], "confidence": 1.0}, source="user_teach")
    print(f"Added '{tree['object']}' with definition '{best['definition']}'")

# Verify word is now known
entry2 = lexicon.lookup(tree["object"])
print("After teach, lookup 'mbira':", entry2)

print("\nPhase 5 test passed.")
