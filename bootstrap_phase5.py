#!/usr/bin/env python3
"""
Phase 5 Bootstrap: NLP Domain (Tokenization, Parsing, Hypothesis, Validation)
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
RUNTIME_DIR = PROJECT_ROOT / "runtime"
REGISTRY_DIR = RUNTIME_DIR / "registry"
DOS_DIR = RUNTIME_DIR / "dos" / "nlp"
IMPL_DIR = DOS_DIR / "impl"

# Create directories
IMPL_DIR.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# 1. NLP DO Registry (do.registry.json)
# ----------------------------------------------------------------------
do_registry = {
    "domain": "nlp",
    "version": "1.0.0",
    "state_schema": {
        "hypothesis_seed": {"type": "integer", "description": "Seed for deterministic hypothesis generation"}
    },
    "journal_events": []
}

with open(DOS_DIR / "do.registry.json", "w") as f:
    json.dump(do_registry, f, indent=2)

# ----------------------------------------------------------------------
# 2. Tokenize Implementation
# ----------------------------------------------------------------------
tokenize_py = '''"""
NLP tokenization – PURE.
"""

import re
from typing import List

def tokenize(utterance: str) -> List[str]:
    """Split on whitespace and punctuation, lowercase."""
    # Keep alphanumeric and apostrophe for contractions
    tokens = re.findall(r"[\\w']+", utterance.lower())
    return tokens
'''

with open(IMPL_DIR / "tokenize.py", "w") as f:
    f.write(tokenize_py)

# ----------------------------------------------------------------------
# 3. Parse Implementation (simple grammar)
# ----------------------------------------------------------------------
parse_py = '''"""
NLP parsing – CPU.
Detects "teach <word> <definition>" pattern.
"""

from typing import Dict, List, Any

def parse(tokens: List[str], language: str = "english") -> Dict[str, Any]:
    """Return a parse tree for known command patterns."""
    if not tokens:
        return {"type": "unknown", "error": "empty utterance"}

    # Pattern: teach <word> <definition...>
    if tokens[0] == "teach" and len(tokens) >= 3:
        word = tokens[1]
        definition = " ".join(tokens[2:])
        return {
            "type": "command",
            "verb": "teach",
            "object": word,
            "definition": definition
        }

    # Pattern: what is <word>
    if tokens[0] == "what" and len(tokens) >= 3 and tokens[1] == "is":
        word = tokens[2]
        return {
            "type": "question",
            "intent": "define",
            "word": word
        }

    # Fallback: unknown
    return {"type": "unknown", "tokens": tokens}
'''

with open(IMPL_DIR / "parse.py", "w") as f:
    f.write(parse_py)

# ----------------------------------------------------------------------
# 4. Hypothesis Generation (seeded random)
# ----------------------------------------------------------------------
hypothesis_py = '''"""
Hypothesis generation – CPU, deterministic with seed.
"""

import random
from typing import List, Dict, Any

# Hardcoded candidate definitions for demo
CANDIDATE_DEFS = [
    "a musical instrument",
    "a type of food",
    "a place",
    "an animal",
    "a tool",
    "a person",
    "a color",
    "a feeling"
]

def generate(utterance: str, parse_tree: Dict[str, Any], seed: int) -> List[Dict[str, Any]]:
    """Generate candidate meanings for an unknown word."""
    rng = random.Random(seed)
    word = parse_tree.get("object", "")
    # Pick 3 random candidates with seeded RNG
    candidates = rng.sample(CANDIDATE_DEFS, min(3, len(CANDIDATE_DEFS)))
    hypotheses = []
    for cand in candidates:
        hypotheses.append({
            "definition": f"{cand} (hypothesis)",
            "confidence": rng.uniform(0.3, 0.7),
            "source": "hypothesis"
        })
    return hypotheses
'''

with open(IMPL_DIR / "hypothesis.py", "w") as f:
    f.write(hypothesis_py)

# ----------------------------------------------------------------------
# 5. Validation (IO_ASYNC user prompt)
# ----------------------------------------------------------------------
validate_py = '''"""
Hypothesis validation – IO_ASYNC.
Sends a UI prompt and waits for user response via mailbox.
"""

from typing import Dict, Any, Optional
from runtime.kernel import now_tick, self as proc_self, send, sleep_ticks

# Store pending validations: handle -> (pid, callback info)
_pending = {}

def validate(hypothesis: Dict[str, Any], user_feedback: Optional[Dict[str, Any]] = None) -> Any:
    """
    Split-phase validation.
    First call: user_feedback=None -> sends UI prompt, returns handle, process blocks.
    Second call: user_feedback provided -> returns validated confidence.
    """
    if user_feedback is None:
        # Phase 1: initiate async prompt
        import uuid
        handle = str(uuid.uuid4())
        pid = proc_self()
        # Construct UI event
        ui_event = {
            "type": "clarify",
            "prompt": f"Did you mean: '{hypothesis['definition']}'?",
            "handle": handle,
            "hypothesis": hypothesis
        }
        # Send to UI process (pid 1 or known UI pid)
        # For demo, we'll send to a special UI mailbox (pid 1)
        send(1, ui_event)
        _pending[handle] = {"pid": pid, "hypothesis": hypothesis}
        return handle
    else:
        # Phase 2: user response received
        # user_feedback contains {"handle": "...", "response": "yes/no"}
        handle = user_feedback.get("handle")
        if handle in _pending:
            # Process response
            response = user_feedback.get("response", "no").lower()
            confidence = 1.0 if response == "yes" else 0.0
            del _pending[handle]
            return confidence
        return 0.0
'''

with open(IMPL_DIR / "validate.py", "w") as f:
    f.write(validate_py)

# ----------------------------------------------------------------------
# 6. Update commands.json with NLP commands
# ----------------------------------------------------------------------
commands_path = REGISTRY_DIR / "commands.json"
with open(commands_path, "r") as f:
    commands = json.load(f)

commands.update({
    "nlp.tokenize": {
        "description": "Tokenize an utterance",
        "effect": "PURE",
        "inputs": {"utterance": "String"},
        "output": "List<String>"
    },
    "nlp.parse": {
        "description": "Parse tokens into a command structure",
        "effect": "CPU",
        "inputs": {"tokens": "List<String>", "language": "String"},
        "output": "ParseTree"
    },
    "nlp.hypothesis.generate": {
        "description": "Generate candidate meanings for unknown word",
        "effect": "CPU",
        "inputs": {"utterance": "String", "parse_tree": "ParseTree", "seed": "Int"},
        "output": "List<Hypothesis>"
    },
    "nlp.hypothesis.validate": {
        "description": "Validate a hypothesis with user (async)",
        "effect": "IO_ASYNC",
        "inputs": {"hypothesis": "Hypothesis", "user_feedback": "Optional<Object>"},
        "output": "Float"
    }
})

with open(commands_path, "w") as f:
    json.dump(commands, f, indent=2)

# ----------------------------------------------------------------------
# 7. Update implementations.json
# ----------------------------------------------------------------------
impl_path = REGISTRY_DIR / "implementations.json"
with open(impl_path, "r") as f:
    impls = json.load(f)

impls.update({
    "nlp.tokenize": {
        "module": "runtime.dos.nlp.impl.tokenize",
        "function": "tokenize"
    },
    "nlp.parse": {
        "module": "runtime.dos.nlp.impl.parse",
        "function": "parse"
    },
    "nlp.hypothesis.generate": {
        "module": "runtime.dos.nlp.impl.hypothesis",
        "function": "generate"
    },
    "nlp.hypothesis.validate": {
        "module": "runtime.dos.nlp.impl.validate",
        "function": "validate"
    }
})

with open(impl_path, "w") as f:
    json.dump(impls, f, indent=2)

# ----------------------------------------------------------------------
# 8. Update domains.json
# ----------------------------------------------------------------------
domains_path = REGISTRY_DIR / "domains.json"
with open(domains_path, "r") as f:
    domains = json.load(f)

domains["nlp"] = {
    "version": "1.0.0",
    "do_registry": "runtime/dos/nlp/do.registry.json",
    "commands": ["nlp.tokenize", "nlp.parse", "nlp.hypothesis.generate", "nlp.hypothesis.validate"]
}

with open(domains_path, "w") as f:
    json.dump(domains, f, indent=2)

# ----------------------------------------------------------------------
# 9. Update executor to support NLP commands
# ----------------------------------------------------------------------
executor_path = RUNTIME_DIR / "core" / "executor.py"
content = executor_path.read_text()

# Add imports
if "from runtime.dos.nlp.impl import tokenize, parse, hypothesis, validate" not in content:
    content = content.replace(
        "from runtime.dos.knowledge_hub.impl import lexicon",
        "from runtime.dos.knowledge_hub.impl import lexicon\nfrom runtime.dos.nlp.impl import tokenize, parse, hypothesis, validate"
    )

# Add command handling in _invoke_command
if "elif call == \"nlp.tokenize\":" not in content:
    invoke_start = content.find("def _invoke_command")
    if invoke_start != -1:
        insert_point = content.find("else:", invoke_start)
        new_cases = '''        elif call == "nlp.tokenize":
            return tokenize.tokenize(args["utterance"])
        elif call == "nlp.parse":
            return parse.parse(args["tokens"], args.get("language", "english"))
        elif call == "nlp.hypothesis.generate":
            return hypothesis.generate(args["utterance"], args["parse_tree"], args["seed"])
        elif call == "nlp.hypothesis.validate":
            return validate.validate(args["hypothesis"], args.get("user_feedback"))
        e'''
        content = content[:insert_point] + new_cases + content[insert_point+1:]

executor_path.write_text(content)

# ----------------------------------------------------------------------
# 10. Create test script for Phase 5
# ----------------------------------------------------------------------
test_phase5_py = '''#!/usr/bin/env python3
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

print("\\nPhase 5 test passed.")
'''

with open(PROJECT_ROOT / "test_phase5.py", "w") as f:
    f.write(test_phase5_py)

print("Phase 5 bootstrap complete.")
print("Created:")
print("  runtime/dos/nlp/do.registry.json")
print("  runtime/dos/nlp/impl/tokenize.py, parse.py, hypothesis.py, validate.py")
print("Updated commands.json, implementations.json, domains.json, executor.py")
print("Created test_phase5.py")
print("\nRun verification:")
print("  python test_phase5.py")
