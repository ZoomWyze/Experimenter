"""Standalone JSON tool client; never imports the environment package."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path


MAX_MESSAGE = 4 * 1024 * 1024


def main():
    # -I -S removes both PYTHONPATH and automatic site/.pth imports. Only this
    # trusted bootstrap and standard library have executed at this point.
    workspace = Path.cwd()
    sys.path.insert(0, str(workspace))
    from candidate_sandbox import confine

    channel = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    # Candidate prints cannot corrupt the RPC channel or fill an unread pipe.
    os.dup2(2, 1)

    def send(value):
        encoded = json.dumps(value, allow_nan=False)
        if len(encoded.encode("utf-8")) > MAX_MESSAGE:
            raise ValueError("candidate message too large")
        channel.write(encoded + "\n")

    def receive():
        line = sys.stdin.buffer.readline(MAX_MESSAGE + 1)
        if not line or len(line) > MAX_MESSAGE:
            raise RuntimeError("tool channel closed")
        return json.loads(line)

    # Optional numpy is preloaded only from the trusted interpreter installation.
    # Filesystem access is closed before candidate import, including top-level
    # candidate code. Only this package's files are subsequently allowed.
    for directory in json.loads(sys.argv[1]):
        sys.path.append(directory)
    numerical_packages = []
    try:
        import numpy
        package = Path(numpy.__file__).resolve().parent
        numerical_packages = [package, package.parent / "numpy.libs"]
    except ImportError:
        pass
    sys.path[:] = [p for p in sys.path if "site-packages" not in p and "dist-packages" not in p]
    try:
        confine(workspace, numerical_packages)
    except BaseException:
        send({"type": "isolation_error"})
        return 3
    send({"type": "ready"})

    class ToolProxy:
        def __getattr__(self, name):
            if name.startswith("_"):
                raise AttributeError(name)

            def call(*args, **kwargs):
                send({"type": "call", "name": name, "args": args, "kwargs": kwargs})
                return receive()

            return call

    try:
        spec = importlib.util.spec_from_file_location("candidate", workspace / "solution.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        solve = getattr(module, "solve", None)
        if not callable(solve):
            raise TypeError("candidate must define solve(lab)")
        value = solve(ToolProxy())
        send({"type": "return", "value": value})
    except BaseException as exc:
        # Never send exception messages/tracebacks containing filesystem paths.
        send({"type": "error", "error": type(exc).__name__})
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
