"""
Extract correction from user message.
Supports patterns: "Actually X is Y", "Correction: X = Y", "No, it's Y for X", etc.
"""

import re
from typing import Dict, Any

def extract_correction(user_message: str, original_claim: str = "") -> Dict[str, Any]:
    """Return dict with 'word' and 'meaning' if correction found."""
    msg = user_message.lower().strip()
    
    # Pattern 1: "actually X is Y" (most common)
    match = re.search(r"actually\s+(\w+)\s+is\s+(.+)", msg)
    if match:
        word = match.group(1)
        definition = match.group(2).strip()
        return {"word": word, "meaning": {"definition": definition, "confidence": 1.0}}
    
    # Pattern 2: "X is Y" (if original_claim provides context)
    if original_claim:
        # Try to extract subject from original claim (simple heuristic)
        # For example, if original said "I think wadi is ..." then extract "wadi"
        words_in_original = original_claim.lower().split()
        potential_word = None
        for i, w in enumerate(words_in_original):
            if w in ("think", "know", "mean") and i+1 < len(words_in_original):
                potential_word = words_in_original[i+1]
                break
        if potential_word:
            match2 = re.search(rf"{potential_word}\s+is\s+(.+)", msg)
            if not match2:
                match2 = re.search(r"it is\s+(.+)", msg)
            if match2:
                definition = match2.group(1).strip()
                return {"word": potential_word, "meaning": {"definition": definition, "confidence": 1.0}}
    
    # Pattern 3: "Correction: X = Y"
    match = re.search(r"correction\s*:\s*(\w+)\s*=\s*(.+)", msg)
    if match:
        word = match.group(1)
        definition = match.group(2).strip()
        return {"word": word, "meaning": {"definition": definition, "confidence": 1.0}}
    
    # Pattern 4: "No, it's Y for X"
    match = re.search(r"no,?\s+it'?s\s+(.+?)\s+for\s+(\w+)", msg)
    if match:
        definition = match.group(1).strip()
        word = match.group(2)
        return {"word": word, "meaning": {"definition": definition, "confidence": 1.0}}
    
    # Pattern 5: "X means Y"
    match = re.search(r"(\w+)\s+means\s+(.+)", msg)
    if match:
        word = match.group(1)
        definition = match.group(2).strip()
        return {"word": word, "meaning": {"definition": definition, "confidence": 1.0}}
    
    # Fallback: if message contains a single word and a definition after colon
    if ":" in msg:
        parts = msg.split(":", 1)
        word = parts[0].strip().split()[-1]  # last word before colon
        definition = parts[1].strip()
        if word and definition:
            return {"word": word, "meaning": {"definition": definition, "confidence": 1.0}}
    
    return {"word": "", "meaning": {}}
