"""Check composed station geometry and camera coverage offline. No RTX or model calls."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from pxr import Usd, UsdGeom
from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES
from phybench_v2.labs.atomic_assets import get_atomic_asset_spec


def check(directory):
    report = {}
    for key, scene in SHARED_LAB_SCENES.items():
        path = directory / (key + ".usdc")
        stage = Usd.Stage.Open(str(path.resolve()))
        index = json.loads(path.with_suffix(".json").read_bytes())
        if scene.validate_geometry() or set(index) != {s.instrument_id for s in scene.stations}:
            raise ValueError("bad layout " + key)
        cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["render", "proxy", "default"])
        count = 0
        if not stage.GetPrimAtPath("/World/Cameras/Overview").IsA(UsdGeom.Camera):
            raise ValueError("missing overview " + key)
        for st in scene.stations:
            name = st.instrument_id
            camera = stage.GetPrimAtPath("/World/Cameras/" + name)
            root = stage.GetPrimAtPath("/World/Stations/" + name)
            if not camera or not root or not camera.IsA(UsdGeom.Camera):
                raise ValueError("missing station " + name)
            children = list(root.GetChildren())
            if (
                not children
                or len(children) != len(index[name]["paths"])
                or not all(p.IsA(UsdGeom.Gprim) for p in children)
            ):
                raise ValueError("missing geometry " + name)
            if index[name]["task"] != get_atomic_asset_spec(key, name).source_task_id:
                raise ValueError("instrument mapping " + name)
            bounds = cache.ComputeWorldBound(root).ComputeAlignedRange()
            a, b = bounds.GetMin(), bounds.GetMax()
            if not (
                st.x_m - st.width_m / 2 <= a[0] < b[0] <= st.x_m + st.width_m / 2
                and st.y_m - st.depth_m / 2 <= a[1] < b[1] <= st.y_m + st.depth_m / 2
                and -0.0001 <= a[2] < b[2] <= st.height_m + 0.001
            ):
                raise ValueError("out of bounds " + name)
            count += len(children)
        report[key] = {
            "stations": len(scene.stations),
            "primitives": count,
            "cameras": 1 + len(scene.stations),
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(check(parser.parse_args().directory), indent=2))
