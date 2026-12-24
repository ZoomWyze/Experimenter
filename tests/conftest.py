"""Keep process-global state changes from leaking between pytest cases."""
from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def restore_environment_and_working_directory():
    """Restore environment and cwd after every test, including unittest cases."""
    original_environment = os.environ.copy()
    original_directory = Path.cwd()
    try:
        yield
    finally:
        for key in tuple(os.environ):
            if key not in original_environment:
                del os.environ[key]
        for key, value in original_environment.items():
            if os.environ.get(key) != value:
                os.environ[key] = value
        if Path.cwd() != original_directory:
            os.chdir(original_directory)
