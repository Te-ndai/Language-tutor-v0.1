"""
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
