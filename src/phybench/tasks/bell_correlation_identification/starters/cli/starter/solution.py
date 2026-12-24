"""Candidate entrypoint: interact through public lab tools only."""
def solve(lab):
    """Inspect help, acquire observations, and submit the scientific result."""
    lab.help()
    raise RuntimeError("Provide an experimental policy through the public tools.")
