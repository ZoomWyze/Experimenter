"""Legacy evidence compatibility for the result-only buffer task.

The current evaluator accepts the actual finished beaker and deliberately does
not assess acquisition history, predictions, or evidence receipts. This module
remains importable for old tooling, but its helpers are diagnostics only and
never return a gate that can affect success.
"""

from __future__ import annotations


def verify(lab, answer):
    """Return no acceptance gates; final science is checked by evaluator."""
    return []


def events(lab):
    """Expose a small diagnostic view of displayed readings when available."""
    rows = []
    for beaker in getattr(lab, "_beakers", []):
        for row in beaker.get("readings", []):
            rows.append({
                "beaker_id": beaker.get("beaker_id"),
                "sequence": row.get("sequence"),
                "ph_display": row.get("ph_display"),
                "delivered_ml": row.get("delivered_ml"),
            })
    return rows


def challenge_checks(lab):
    """Evidence checks are intentionally not assessed under result-only."""
    return []


def prospective(lab):
    """Compatibility shim: prospective commitments do not control success."""
    return []
