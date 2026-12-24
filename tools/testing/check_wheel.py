"""Build-independent wheel checks in an isolated installation outside the checkout."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PROBE = r'''
import json, os, threading, urllib.request
from pathlib import Path
os.environ["PHYBENCH_STUDIO_ACCESS_TOKEN"] = "wheel-test-" + "x" * 40
import phybench
from phybench.tasks import BUILTIN_TASKS
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio import server
server.MANAGER = object()
assert Path(phybench.__file__).resolve().is_relative_to(Path.cwd() / "installed")
for name in ("friction", "collision_1d", "gravity", "titration"):
    lab = get_robot_free_plugin(name).create_lab(seed=0, output_dir=Path.cwd() / name)
    assert lab.help()["success"]
httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.StudioHandler)
thread = threading.Thread(target=httpd.serve_forever, daemon=True)
thread.start()
try:
    for path in ("/", "/static/vendor/katex.min.css", "/static/vendor/fonts/KaTeX_Main-Regular.woff2"):
        request = urllib.request.Request(f"http://127.0.0.1:{httpd.server_port}" + path,
            headers={"Authorization": "Bearer " + server.ACCESS_TOKEN})
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.status == 200 and len(response.read()) > 0
finally:
    httpd.shutdown()
    httpd.server_close()
    thread.join()
print(json.dumps({"installed_tasks": len(BUILTIN_TASKS.ids()), "numeric_configs": "passed", "http_static": "passed"}))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    wheel = args.wheel.resolve()
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        for name in ("phybench/studio/static/index.html", "phybench/tasks/friction/configs/difficulty_v1.json",
                     "phybench/tasks/collision_1d/configs/difficulty_v2.json",
                     "phybench/studio/static/vendor/fonts/KaTeX_Main-Regular.woff2"):
            if name not in names:
                raise ValueError("wheel missing " + name)
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "installed"
        subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), str(wheel)], check=True)
        environment = dict(os.environ, PYTHONPATH=str(target), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, "-c", PROBE], cwd=directory, env=environment, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
