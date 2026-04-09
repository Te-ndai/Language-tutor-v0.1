"""
Registry loader with validation and lookup.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional

REGISTRY_DIR = Path(__file__).parent

_cache: Dict[str, Dict[str, Any]] = {}

def _load_json(filename: str) -> Dict[str, Any]:
    path = REGISTRY_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Registry file missing: {path}")
    with open(path, 'r') as f:
        return json.load(f)

def load_types() -> Dict[str, Any]:
    if 'types' not in _cache:
        _cache['types'] = _load_json('types.json')
    return _cache['types']

def load_commands() -> Dict[str, Any]:
    if 'commands' not in _cache:
        _cache['commands'] = _load_json('commands.json')
    return _cache['commands']

def load_implementations() -> Dict[str, Any]:
    if 'implementations' not in _cache:
        _cache['implementations'] = _load_json('implementations.json')
    return _cache['implementations']

def get_type(type_name: str) -> Optional[Dict[str, Any]]:
    types = load_types()
    return types.get(type_name)

def get_command(command_name: str) -> Optional[Dict[str, Any]]:
    commands = load_commands()
    return commands.get(command_name)

def get_implementation(command_name: str) -> Optional[Dict[str, Any]]:
    impls = load_implementations()
    return impls.get(command_name)

def validate_all() -> bool:
    """Check that all commands have implementations and types exist."""
    commands = load_commands()
    impls = load_implementations()
    types = load_types()
    for cmd_name in commands:
        if cmd_name not in impls:
            print(f"Missing implementation for command: {cmd_name}")
            return False
        # TODO: check input/output types exist
    return True

def load_apps() -> Dict[str, Any]:
    """Load apps.json registry."""
    if 'apps' not in _cache:
        _cache['apps'] = _load_json('apps.json')
    return _cache['apps']
