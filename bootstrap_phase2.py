#!/usr/bin/env python3
"""
Phase 2 Bootstrap: Registry & Core Types
Generates all required JSON registries and Python modules.
"""

import json
import hashlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
RUNTIME_DIR = PROJECT_ROOT / "runtime"
REGISTRY_DIR = RUNTIME_DIR / "registry"
CORE_DIR = RUNTIME_DIR / "core"
DASHBOARD_DIR = RUNTIME_DIR / "dashboard"

# Ensure directories exist
for d in [REGISTRY_DIR, CORE_DIR, DASHBOARD_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# 1. Write types.json
# ----------------------------------------------------------------------
types = {
    "Unit@1.0.0": {
        "description": "Void / no value",
        "schema": {"type": "null"}
    },
    "Bool": {
        "description": "Boolean true/false",
        "schema": {"type": "boolean"}
    },
    "Int": {
        "description": "Signed 64‑bit integer",
        "schema": {"type": "integer"}
    },
    "String": {
        "description": "UTF‑8 string",
        "schema": {"type": "string"}
    },
    "Tick": {
        "description": "Kernel tick counter",
        "schema": {"type": "integer", "minimum": 0}
    },
    "PID": {
        "description": "Process identifier",
        "schema": {"type": "integer", "minimum": 1}
    },
    "Handle": {
        "description": "Opaque async operation handle",
        "schema": {"type": "string"}
    },
    "Vec2": {
        "description": "2D point",
        "schema": {
            "type": "object",
            "properties": {"x": {"type": "number"}, "y": {"type": "number"}},
            "required": ["x", "y"]
        }
    },
    "Color": {
        "description": "RGBA color",
        "schema": {
            "type": "object",
            "properties": {
                "r": {"type": "integer", "minimum": 0, "maximum": 255},
                "g": {"type": "integer", "minimum": 0, "maximum": 255},
                "b": {"type": "integer", "minimum": 0, "maximum": 255},
                "a": {"type": "integer", "minimum": 0, "maximum": 255}
            },
            "required": ["r", "g", "b"]
        }
    },
    "Rect": {
        "description": "Axis‑aligned rectangle",
        "schema": {
            "type": "object",
            "properties": {
                "x": {"type": "number"}, "y": {"type": "number"},
                "w": {"type": "number"}, "h": {"type": "number"}
            },
            "required": ["x", "y", "w", "h"]
        }
    },
    "Key": {
        "description": "Keyboard key event",
        "schema": {
            "type": "object",
            "properties": {
                "keycode": {"type": "string"},
                "pressed": {"type": "boolean"}
            },
            "required": ["keycode", "pressed"]
        }
    },
    "UIEvent": {
        "description": "User interface event",
        "schema": {
            "type": "object",
            "properties": {
                "type": {"type": "string"},
                "payload": {}
            },
            "required": ["type"]
        }
    },
    "DrawCmd": {
        "description": "Drawing command (union of rect/text/line)",
        "schema": {
            "oneOf": [
                {"type": "object", "properties": {"cmd": {"const": "rect"}, "rect": {"$ref": "Rect"}, "color": {"$ref": "Color"}}},
                {"type": "object", "properties": {"cmd": {"const": "text"}, "pos": {"$ref": "Vec2"}, "text": {"type": "string"}, "color": {"$ref": "Color"}}}
            ]
        }
    },
    "DrawList": {
        "description": "List of drawing commands",
        "schema": {
            "type": "array",
            "items": {"$ref": "DrawCmd"}
        }
    },
    "AudioTone": {
        "description": "Tone specification",
        "schema": {
            "type": "object",
            "properties": {
                "frequency": {"type": "integer", "minimum": 20},
                "duration_ms": {"type": "integer", "minimum": 1}
            },
            "required": ["frequency", "duration_ms"]
        }
    },
    "GameState": {
        "description": "Placeholder for future game domain",
        "schema": {"type": "object", "additionalProperties": True}
    }
}

with open(REGISTRY_DIR / "types.json", "w") as f:
    json.dump(types, f, indent=2)

# ----------------------------------------------------------------------
# 2. Write commands.json (kernel commands first)
# ----------------------------------------------------------------------
commands = {
    "proc.spawn": {
        "description": "Create a new process",
        "effect": "CPU",
        "inputs": {"app_id": "String", "entry_chain": "String", "capability_grant": "String"},
        "output": "PID"
    },
    "proc.send": {
        "description": "Send an event to a process mailbox",
        "effect": "CPU",
        "inputs": {"pid": "PID", "event": "UIEvent"},
        "output": "Unit@1.0.0"
    },
    "proc.self": {
        "description": "Return current process PID",
        "effect": "PURE",
        "inputs": {},
        "output": "PID"
    },
    "time.now_tick": {
        "description": "Current kernel tick",
        "effect": "PURE",
        "inputs": {},
        "output": "Tick"
    },
    "time.sleep_ticks": {
        "description": "Block current process for N ticks",
        "effect": "IO_ASYNC",
        "inputs": {"ticks": "Tick"},
        "output": "Unit@1.0.0"
    }
}

with open(REGISTRY_DIR / "commands.json", "w") as f:
    json.dump(commands, f, indent=2)

# ----------------------------------------------------------------------
# 3. Write implementations.json (map commands to Python functions)
# ----------------------------------------------------------------------
implementations = {
    "proc.spawn": {
        "module": "runtime.kernel",
        "function": "spawn"
    },
    "proc.send": {
        "module": "runtime.kernel",
        "function": "send"
    },
    "proc.self": {
        "module": "runtime.kernel",
        "function": "self"
    },
    "time.now_tick": {
        "module": "runtime.kernel.clock",
        "function": "get_tick"
    },
    "time.sleep_ticks": {
        "module": "runtime.kernel",
        "function": "sleep_ticks"
    }
}

with open(REGISTRY_DIR / "implementations.json", "w") as f:
    json.dump(implementations, f, indent=2)

# ----------------------------------------------------------------------
# 4. Write domains.json (empty for now)
# ----------------------------------------------------------------------
with open(REGISTRY_DIR / "domains.json", "w") as f:
    json.dump({}, f)

# ----------------------------------------------------------------------
# 5. Write apps.json (empty)
# ----------------------------------------------------------------------
with open(REGISTRY_DIR / "apps.json", "w") as f:
    json.dump({}, f)

# ----------------------------------------------------------------------
# 6. Write core/types.py – canonical JSON + hashing
# ----------------------------------------------------------------------
types_py = '''"""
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
'''

with open(CORE_DIR / "types.py", "w") as f:
    f.write(types_py)

# ----------------------------------------------------------------------
# 7. Write registry/loader.py – load and validate registries
# ----------------------------------------------------------------------
loader_py = '''"""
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
'''

with open(REGISTRY_DIR / "loader.py", "w") as f:
    f.write(loader_py)

# ----------------------------------------------------------------------
# 8. Create minimal dashboard terminal (just to verify registry)
# ----------------------------------------------------------------------
dashboard_py = '''#!/usr/bin/env python3
"""
Dashboard CLI for inspecting registry and system state.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from runtime.registry import loader

def cmd_show_types():
    types = loader.load_types()
    for name, info in types.items():
        print(f"{name}: {info['description']}")

def cmd_show_commands():
    commands = loader.load_commands()
    for name, info in commands.items():
        print(f"{name} ({info['effect']}): {info['description']}")

def main():
    if len(sys.argv) < 2:
        print("Usage: python -m runtime.dashboard.terminal <command>")
        print("Commands: types, commands, validate")
        return
    cmd = sys.argv[1]
    if cmd == "types":
        cmd_show_types()
    elif cmd == "commands":
        cmd_show_commands()
    elif cmd == "validate":
        ok = loader.validate_all()
        print("Registry valid" if ok else "Registry invalid")
    else:
        print(f"Unknown command: {cmd}")

if __name__ == "__main__":
    main()
'''

with open(DASHBOARD_DIR / "terminal.py", "w") as f:
    f.write(dashboard_py)

# Also create __init__.py in dashboard so it's a package
(DASHBOARD_DIR / "__init__.py").touch()

print("Phase 2 bootstrap complete.")
print("Registry files created in runtime/registry/")
print("Core types module: runtime/core/types.py")
print("Dashboard entry: runtime/dashboard/terminal.py")
