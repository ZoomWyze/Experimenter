"""Reject grading details in public contracts; do not silently rewrite scientific goals."""
from __future__ import annotations

import re

# Apparatus rounding and physical operating/repair goals remain public. These
# patterns identify grading comparisons and numerical grading allowances.
_PRIVATE_KEYS = re.compile(r'(?i)^(?:result_precision|evaluation_precision|score_weights|hard_gates|ph_tolerance|capacity_relative_tolerance)$')
_GRADING_TEXT = re.compile(
    r'(?i)\b(?:relative|absolute)\s+(?:(?:[\w-]+)\s+){0,6}errors?\b|'
    r'\b(?:maximum|maximal)\s+(?:(?:[\w-]+)\s+){0,7}errors?\b|'
    r'\berrors?\s*(?:<=|>=|≤|≥|<|>)|'
    r'\b(?:numerical|arithmetic|boundary|comparison)\s+(?:(?:[\w-]+)\s+){0,4}(?:slack|allowance)\b|'
    r'\bfloating[- ]point\s+(?:(?:[\w-]+)\s+){0,4}(?:slack|allowance)\b|'
    r'\babs\s*\(\s*(?:actual|reported|estimate|volume_mL|x-public_target)\b[^\n;]*?(?:<=|≤)|'
    r'\b\w+_answer\s*[-+][^\n;]*?(?:<=|≤)|'
    r'\bEntire-domain comparisons\s+use\s+[^.!?\n]*sign checks|'
    r'\ball\s+inequalities\s+(?:include\s+(?:their\s+)?boundaries|are\s+(?:boundary[- ]?)?inclusive)\b|'
    r'\b(?:evaluation|verification|grading)\s+uses?\s+[^.!?\n]*(?:grid|endpoints|queries)|'
    r'\b\d+[- ]frequency\s+by\s+\d+[- ]resistor\s+query\s+grid\b|'
    r'\bwithin\s+\d+(?:\.\d+)?\s*%|'
    r'\b(?:target|goal|acceptance|acceptable|must\s+be|requirement|capacity)[^!?\n]{0,40}(?:\+/-|\u00b1)\s*\d+(?:\.\d+)?|'
    r'\b(?:tolerance|tolerances)\b|Scientific acceptance\s*:'
)


def precision_problems(value, path='public'):
    """Return paths and phrases for review, preserving the original public value."""
    problems = []
    if isinstance(value, dict):
        for key, item in value.items():
            child = f'{path}.{key}'
            if _PRIVATE_KEYS.search(str(key)):
                problems.append((child, str(key)))
            problems.extend(precision_problems(item, child))
    elif isinstance(value, (tuple, list)):
        for index, item in enumerate(value):
            problems.extend(precision_problems(item, f'{path}[{index}]'))
    elif isinstance(value, str):
        for sentence in re.split(r'(?<=[.!?])\s+|\n+', value):
            # Declared normal display rounding is apparatus information.
            for match in _GRADING_TEXT.finditer(sentence):
                apparatus = re.search(r'(?i)\bnormal\s+(?:(?:TLC\s+)?position\s+)?$', sentence[:match.start()])
                if apparatus and re.fullmatch(r'(?i)errors?\s*(?:<=|>=|≤|≥|<|>)', match[0]):
                    continue
                problems.append((path, match[0]))
    return problems


def require_private_precision(value, path='public'):
    problems = precision_problems(value, path)
    if problems:
        location, phrase = problems[0]
        raise ValueError(f'Private evaluation precision in {location}: {phrase}')
