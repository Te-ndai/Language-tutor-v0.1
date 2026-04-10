
def template(template: str, variables: dict) -> str:
    """Simple template substitution using {key} format."""
    return template.format(**variables)
