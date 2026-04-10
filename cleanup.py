#!/usr/bin/env python3
import os
import shutil
from pathlib import Path

# List of files/directories to delete (relative to project root)
to_delete = [
    # Bootstrap scripts (already used to generate registry, no longer needed)
    "bootstrap_phase2.py",
    "bootstrap_phase3.py",
    "bootstrap_phase4.py",
    "bootstrap_phase5.py",
    "bootstrap_phase6.py",
    # Old test scripts
    "test_phase3.py",
    "test_phase4.py",
    "test_phase5.py",
    "test_kernel.py",
    "test_journal_verify.py",
    # Old run scripts (replaced by run_conversation.py or groq_chat_fixed.py)
    "run_tutor.py",
    "launch_tutor.py",
    # Unrelated multitenant upgrade
    "upgrade_to_multitenant.py",
    # Temporary fix scripts (no longer needed)
    "fix_v0.2.py",
    "final_fix.py",
    "fix_circular_import.py",
    "fix_app_import.py",
    "fix_ui_display.py",
    "restore_executor.py",
    "final_fix_import.py",
    # Dead adapter (local Gemma, replaced by Groq API)
    "runtime/adapters/gemma_adapter.py",
    # Old simple_chat (tries local Gemma) - optional, keep if you want
    # "simple_chat.py",  # uncomment if you want to delete
    # Old groq_chat (broken version)
    "groq_chat.py",
]

# Also remove empty __pycache__ directories
pycache_dirs = []
for root, dirs, files in os.walk("."):
    if "__pycache__" in dirs:
        pycache_dirs.append(os.path.join(root, "__pycache__"))

print("The following files/directories will be DELETED:")
for f in to_delete:
    if Path(f).exists():
        print(f"  {f}")
for d in pycache_dirs:
    print(f"  {d} (__pycache__)")

print("\nWARNING: This action is irreversible.")
confirm = input("Type 'yes' to proceed: ")
if confirm.lower() == "yes":
    for f in to_delete:
        p = Path(f)
        if p.exists():
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            print(f"Deleted: {f}")
    for d in pycache_dirs:
        shutil.rmtree(d)
        print(f"Deleted: {d}")
    print("Cleanup complete.")
else:
    print("Aborted.")
