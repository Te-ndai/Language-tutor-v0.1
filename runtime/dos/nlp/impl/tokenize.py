"""
NLP tokenization – PURE.
"""

import re
from typing import List

def tokenize(utterance: str) -> List[str]:
    """Split on whitespace and punctuation, lowercase."""
    # Keep alphanumeric and apostrophe for contractions
    tokens = re.findall(r"[\w']+", utterance.lower())
    return tokens
