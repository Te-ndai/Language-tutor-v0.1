"""
Canonical JSON serialization and hashing for deterministic behavior.
"""

import json
import hashlib
from typing import Any

def canonical_dumps(obj: Any) -> str:
    """Serialize to JSON with sorted keys (deterministic output)."""
    return json.dumps(obj, sort_keys=True, separators=(',', ':'))

def hash_object(obj: Any) -> str:
    """Compute SHA256 hash of canonical JSON representation."""
    json_str = canonical_dumps(obj)
    return hashlib.sha256(json_str.encode('utf-8')).hexdigest()

def validate_type(value: Any, type_name: str, registry: dict) -> bool:
    """Validate a value against a registered type schema. (Stub for now)"""
    # In Phase 2 we just trust the type; full JSON schema validation added later.
    return True
