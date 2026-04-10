"""
Gemma commands – IO_ASYNC, uses adapter.
"""

from runtime.adapters.gemma_adapter import generate_async

def generate(prompt: str, max_tokens: int = 150, temperature: float = 0.7) -> str:
    """Start async generation, return handle."""
    return generate_async(prompt, max_tokens, temperature)
