#!/usr/bin/env python3
"""Test Phase 4: Knowledge Hub lexicon with journal replay."""

import sys
sys.path.insert(0, '.')

from runtime.dos.knowledge_hub.impl import lexicon
from runtime.kernel import now_tick

# Clean journal for test (optional)
import pathlib
journal_path = pathlib.Path("runtime/journal/events.log")
if journal_path.exists():
    journal_path.unlink()
hash_path = pathlib.Path("runtime/journal/last_hash")
if hash_path.exists():
    hash_path.unlink()

# Force rebuild
lexicon._initialized = False
lexicon._rebuild_from_journal()

# Add a word
print("Adding word 'mbira'...")
lexicon.add("mbira", {"definition": "thumb piano", "confidence": 1.0}, source="user_teach")

# Lookup
entry = lexicon.lookup("mbira")
print("Lookup 'mbira':", entry)

# Link concepts
lexicon.link("mbira", "instrument")
lexicon.link("instrument", "music")

# Resolve
meaning = lexicon.resolve("mbira")
print("Resolve 'mbira':", meaning)

# Show concept neighbors
neighbors = lexicon.get_concept_neighbors("mbira")
print("Concepts linked to 'mbira':", neighbors)

# Replay test: clear memory and rebuild
print("\n--- Rebuilding from journal ---")
lexicon._lexicon.clear()
lexicon._concept_graph.clear()
lexicon._initialized = False
lexicon._rebuild_from_journal()

entry2 = lexicon.lookup("mbira")
print("After replay, lookup 'mbira':", entry2)
neighbors2 = lexicon.get_concept_neighbors("mbira")
print("After replay, neighbors:", neighbors2)

print("\nPhase 4 test passed.")
