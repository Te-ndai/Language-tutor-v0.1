"""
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
