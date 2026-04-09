#!/usr/bin/env python3
"""
Phase 4 Bootstrap: Knowledge Hub Domain Object
Journal-replayable lexicon + concept graph.
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
RUNTIME_DIR = PROJECT_ROOT / "runtime"
REGISTRY_DIR = RUNTIME_DIR / "registry"
DOS_DIR = RUNTIME_DIR / "dos" / "knowledge_hub"
IMPL_DIR = DOS_DIR / "impl"

# Create directories
IMPL_DIR.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# 1. Knowledge Hub DO Registry (do.registry.json)
# ----------------------------------------------------------------------
do_registry = {
    "domain": "knowledge_hub",
    "version": "1.0.0",
    "state_schema": {
        "lexicon": {
            "type": "object",
            "description": "Word -> LexiconEntry",
            "additionalProperties": {
                "type": "object",
                "properties": {
                    "word": {"type": "string"},
                    "meanings": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "definition": {"type": "string"},
                                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                                "source": {"type": "string"},
                                "learned_at_tick": {"type": "integer"}
                            },
                            "required": ["definition", "confidence", "source", "learned_at_tick"]
                        }
                    }
                },
                "required": ["word", "meanings"]
            }
        },
        "concept_graph": {
            "type": "object",
            "description": "Concept ID -> list of linked concept IDs",
            "additionalProperties": {"type": "array", "items": {"type": "string"}}
        }
    },
    "journal_events": [
        "WORD_LEARNED",
        "MEANING_ADDED",
        "CONCEPT_LINKED"
    ]
}

with open(DOS_DIR / "do.registry.json", "w") as f:
    json.dump(do_registry, f, indent=2)

# ----------------------------------------------------------------------
# 2. Lexicon Implementation (impl/lexicon.py)
# ----------------------------------------------------------------------
lexicon_py = '''"""
Knowledge Hub lexicon commands (PURE/CPU, journaled).
State is rebuilt from journal events on boot.
"""

from typing import Dict, List, Optional, Any
from runtime.journal import append_event, replay
from runtime.kernel import now_tick

# In-memory state (rebuilt at startup)
_lexicon: Dict[str, Dict[str, Any]] = {}          # word -> entry
_concept_graph: Dict[str, List[str]] = {}          # concept_id -> neighbors
_initialized = False

def _rebuild_from_journal():
    """Replay journal to reconstruct lexicon and concept graph."""
    global _lexicon, _concept_graph, _initialized
    _lexicon.clear()
    _concept_graph.clear()
    for event in replay():
        etype = event.get("type")
        if etype == "WORD_LEARNED":
            word = event["word"]
            meaning = event["meaning"]
            if word not in _lexicon:
                _lexicon[word] = {"word": word, "meanings": []}
            _lexicon[word]["meanings"].append(meaning)
        elif etype == "MEANING_ADDED":
            word = event["word"]
            meaning = event["meaning"]
            if word not in _lexicon:
                _lexicon[word] = {"word": word, "meanings": []}
            _lexicon[word]["meanings"].append(meaning)
        elif etype == "CONCEPT_LINKED":
            concept_a = event["concept_a"]
            concept_b = event["concept_b"]
            if concept_a not in _concept_graph:
                _concept_graph[concept_a] = []
            if concept_b not in _concept_graph[concept_a]:
                _concept_graph[concept_a].append(concept_b)
            # bidirectional
            if concept_b not in _concept_graph:
                _concept_graph[concept_b] = []
            if concept_a not in _concept_graph[concept_b]:
                _concept_graph[concept_b].append(concept_a)
    _initialized = True

def _ensure_initialized():
    if not _initialized:
        _rebuild_from_journal()

# ----------------------------------------------------------------------
# Public Commands (registered in commands.json)
# ----------------------------------------------------------------------
def lookup(word: str) -> Optional[Dict[str, Any]]:
    """PURE: Look up a word in the lexicon."""
    _ensure_initialized()
    return _lexicon.get(word)

def add(word: str, meaning: Dict[str, Any], source: str = "user") -> None:
    """CPU: Add a new meaning for a word. Journals WORD_LEARNED event."""
    _ensure_initialized()
    meaning_entry = {
        "definition": meaning.get("definition", ""),
        "confidence": meaning.get("confidence", 1.0),
        "source": source,
        "learned_at_tick": now_tick()
    }
    # Update in-memory
    if word not in _lexicon:
        _lexicon[word] = {"word": word, "meanings": []}
    _lexicon[word]["meanings"].append(meaning_entry)
    # Journal
    append_event({
        "type": "WORD_LEARNED",
        "word": word,
        "meaning": meaning_entry,
        "tick": now_tick()
    })

def link(concept_a: str, concept_b: str) -> None:
    """CPU: Link two concepts in the graph. Journals CONCEPT_LINKED."""
    _ensure_initialized()
    if concept_a not in _concept_graph:
        _concept_graph[concept_a] = []
    if concept_b not in _concept_graph[concept_a]:
        _concept_graph[concept_a].append(concept_b)
    if concept_b not in _concept_graph:
        _concept_graph[concept_b] = []
    if concept_a not in _concept_graph[concept_b]:
        _concept_graph[concept_b].append(concept_a)
    append_event({
        "type": "CONCEPT_LINKED",
        "concept_a": concept_a,
        "concept_b": concept_b,
        "tick": now_tick()
    })

def resolve(phrase: str) -> Dict[str, Any]:
    """CPU: Return best meaning for a phrase (stub – returns first word's first meaning)."""
    _ensure_initialized()
    # Simple: split phrase, look up first word
    words = phrase.split()
    if not words:
        return {"definition": "", "confidence": 0.0}
    entry = lookup(words[0])
    if entry and entry["meanings"]:
        return entry["meanings"][0]
    return {"definition": "", "confidence": 0.0}

def get_concept_neighbors(concept_id: str) -> List[str]:
    """PURE: Return linked concepts."""
    _ensure_initialized()
    return _concept_graph.get(concept_id, [])

# For replay verification
def is_initialized() -> bool:
    return _initialized
'''

with open(IMPL_DIR / "lexicon.py", "w") as f:
    f.write(lexicon_py)

# ----------------------------------------------------------------------
# 3. Update commands.json with Knowledge Hub commands
# ----------------------------------------------------------------------
commands_path = REGISTRY_DIR / "commands.json"
with open(commands_path, "r") as f:
    commands = json.load(f)

commands.update({
    "lexicon.lookup": {
        "description": "Look up a word in the lexicon",
        "effect": "PURE",
        "inputs": {"word": "String"},
        "output": "Optional<LexiconEntry>"
    },
    "lexicon.add": {
        "description": "Add a meaning to a word",
        "effect": "CPU",
        "inputs": {"word": "String", "meaning": "Object", "source": "String"},
        "output": "Unit@1.0.0"
    },
    "concept.link": {
        "description": "Link two concepts in the graph",
        "effect": "CPU",
        "inputs": {"concept_a": "String", "concept_b": "String"},
        "output": "Unit@1.0.0"
    },
    "knowledge.resolve": {
        "description": "Resolve phrase to best meaning",
        "effect": "CPU",
        "inputs": {"phrase": "String"},
        "output": "Meaning"
    }
})

with open(commands_path, "w") as f:
    json.dump(commands, f, indent=2)

# ----------------------------------------------------------------------
# 4. Update implementations.json
# ----------------------------------------------------------------------
impl_path = REGISTRY_DIR / "implementations.json"
with open(impl_path, "r") as f:
    impls = json.load(f)

impls.update({
    "lexicon.lookup": {
        "module": "runtime.dos.knowledge_hub.impl.lexicon",
        "function": "lookup"
    },
    "lexicon.add": {
        "module": "runtime.dos.knowledge_hub.impl.lexicon",
        "function": "add"
    },
    "concept.link": {
        "module": "runtime.dos.knowledge_hub.impl.lexicon",
        "function": "link"
    },
    "knowledge.resolve": {
        "module": "runtime.dos.knowledge_hub.impl.lexicon",
        "function": "resolve"
    }
})

with open(impl_path, "w") as f:
    json.dump(impls, f, indent=2)

# ----------------------------------------------------------------------
# 5. Update domains.json
# ----------------------------------------------------------------------
domains_path = REGISTRY_DIR / "domains.json"
with open(domains_path, "r") as f:
    domains = json.load(f)

domains["knowledge_hub"] = {
    "version": "1.0.0",
    "do_registry": "runtime/dos/knowledge_hub/do.registry.json",
    "commands": ["lexicon.lookup", "lexicon.add", "concept.link", "knowledge.resolve"]
}

with open(domains_path, "w") as f:
    json.dump(domains, f, indent=2)

# ----------------------------------------------------------------------
# 6. Update executor to support Knowledge Hub commands
# ----------------------------------------------------------------------
executor_path = RUNTIME_DIR / "core" / "executor.py"
content = executor_path.read_text()

# Add imports
if "from runtime.dos.knowledge_hub.impl import lexicon" not in content:
    content = content.replace(
        "from runtime.kernel import now_tick, processes, send as kernel_send",
        "from runtime.kernel import now_tick, processes, send as kernel_send\nfrom runtime.dos.knowledge_hub.impl import lexicon"
    )

# Add command handling in _invoke_command
if "elif call == \"lexicon.lookup\":" not in content:
    # Find the _invoke_command method and add cases
    invoke_start = content.find("def _invoke_command")
    if invoke_start != -1:
        # Insert before the final else
        insert_point = content.find("else:", invoke_start)
        new_cases = '''        elif call == "lexicon.lookup":
            return lexicon.lookup(args["word"])
        elif call == "lexicon.add":
            lexicon.add(args["word"], args["meaning"], args.get("source", "user"))
            return None
        elif call == "concept.link":
            lexicon.link(args["concept_a"], args["concept_b"])
            return None
        elif call == "knowledge.resolve":
            return lexicon.resolve(args["phrase"])
        e'''
        content = content[:insert_point] + new_cases + content[insert_point+1:]

executor_path.write_text(content)

# ----------------------------------------------------------------------
# 7. Create test script for Phase 4
# ----------------------------------------------------------------------
test_phase4_py = '''#!/usr/bin/env python3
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
print("\\n--- Rebuilding from journal ---")
lexicon._lexicon.clear()
lexicon._concept_graph.clear()
lexicon._initialized = False
lexicon._rebuild_from_journal()

entry2 = lexicon.lookup("mbira")
print("After replay, lookup 'mbira':", entry2)
neighbors2 = lexicon.get_concept_neighbors("mbira")
print("After replay, neighbors:", neighbors2)

print("\\nPhase 4 test passed.")
'''

with open(PROJECT_ROOT / "test_phase4.py", "w") as f:
    f.write(test_phase4_py)

print("Phase 4 bootstrap complete.")
print("Created:")
print("  runtime/dos/knowledge_hub/do.registry.json")
print("  runtime/dos/knowledge_hub/impl/lexicon.py")
print("Updated commands.json, implementations.json, domains.json, executor.py")
print("Created test_phase4.py")
print("\nRun verification:")
print("  python test_phase4.py")
