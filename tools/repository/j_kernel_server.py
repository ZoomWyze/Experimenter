"""Operator-only, offline native V2 development service. No public network or model route."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import socket
import socketserver
import sys
import tempfile

from phybench_v2 import KERNEL_VERSION
from phybench_v2.core.state import MAX_TOOL_REQUESTS
from phybench_v2.labs import open_task_lab
from tools.repository import j_native_check as j
from tools.repository.prepare_release import verify, manifest_at

SOCKET = "/tmp/benchtop-j.sock"
LIMIT = 1024 * 1024


def run(request, plan, *, profile="p0"):
    if set(request) not in ({"task", "level", "seed"}, {"task", "level", "seed", "actions"}):
        raise ValueError("invalid fields")
    task, level, seed = request["task"], request["level"], request["seed"]
    j.require(type(seed) is int and 0 <= seed < 1000 and level in j.LEVELS, "development only")
    spec = plan[task]
    steps = request.get("actions", list(j.actions(task, spec)))
    j.require(type(steps) is list and 0 < len(steps) <= MAX_TOOL_REQUESTS, "invalid budget")
    with open_task_lab(task, difficulty=level, seed=seed, profile=profile) as lab:
        tools = set(lab.available_tools()["task_tools"])
        if profile == "p0":
            tools.update(lab.lab_tools())
            tools.update(lab.aliases)
            if "actions" not in request:
                return dict(task=task, level=level, seed=seed, profile=profile, native_v2=True,
                            history=[], catalog=lab.full_lab_tool_catalog())
        j.require(lab.native_v2 and not tools.intersection(j.PRIVATE), "native tools unavailable")
        history = []
        for name, kwargs in steps:
            j.require(name in tools and type(kwargs) is dict and not lab.kernel.submitted, "invalid operation")
            previous = lab.kernel.acquisition_index
            if name == "submit":
                response = lab.dispatch(name, args=[kwargs])
                j.require(response.get("success") and lab.kernel.submitted, "invalid submission")
                history.append(dict(action=name, submitted=True))
                continue
            response = lab.dispatch(name, kwargs=kwargs)
            j.require(response.get("success") is True, "invalid action")
            row = dict(action=name, result=response.get("result", response))
            if previous != lab.kernel.acquisition_index:
                event = lab.tracker.replay_event(lab.underlying._event_id(previous))
                j.require(event.acquisition_index == previous and event.episode_id == lab.episode_id,
                          "event mismatch")
                row["display"] = asdict(event)
            history.append(row)
        j.require(lab.kernel.verify_event_chain() and lab.kernel.budget_compliant, "invalid history")
        return dict(task=task, level=level, seed=seed, profile=profile, native_v2=True, history=history)


def serve():
    manifest = manifest_at("/app/manifest.json")
    verify(j.ROOT, manifest)
    plan = j.controls()
    info = dict(release=manifest["release_id"], source=j.identity(), kernel=KERNEL_VERSION,
                tasks=len(plan), max_requests=MAX_TOOL_REQUESTS, mode="development", formal=False, model_enabled=False)

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(30)
            try:
                line = self.rfile.readline(LIMIT + 1)
                j.require(len(line) <= LIMIT, "oversize")
                request = json.loads(line)
                result = info if request == {"health": True} else run(request, plan)
                data = json.dumps(dict(ok=True, result=result), allow_nan=False)
            except Exception:
                data = '{"ok":false,"error":"request rejected"}'
            self.wfile.write((data + "\n").encode())

    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        # Unix socket only inside this CPU container. No host listener.
        path = Path(tmp) / "kernel.sock"
        with socketserver.UnixStreamServer(str(path), Handler) as server:
            os.symlink(path, SOCKET)
            try:
                print(json.dumps(info), flush=True)
                server.serve_forever()
            finally:
                Path(SOCKET).unlink(missing_ok=True)


def client(request):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(120)
        sock.connect(SOCKET)
        sock.sendall(json.dumps(request, allow_nan=False).encode() + b"\n")
        response = json.loads(sock.makefile("rb").readline())
        j.require(response["ok"] is True, "request rejected")
        return response["result"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["serve", "health", "request", "probe"])
    mode = parser.parse_args().mode
    if mode == "serve":
        serve()
    elif mode == "health":
        print(json.dumps(client({"health": True})))
    elif mode == "request":
        print(json.dumps(client(json.load(sys.stdin))))
    else:
        for name in j.controls():
            for difficulty in j.LEVELS:
                print(json.dumps(client(dict(task=name, level=difficulty, seed=0))), flush=True)
