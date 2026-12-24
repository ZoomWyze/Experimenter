"""Compose station instrument surfaces offline. No renderer, GPU or visual evaluation."""
from pathlib import Path
import json
import tempfile

from pxr import Usd, UsdGeom, UsdShade
from phybench.tasks.circuit.assets import CircuitBench
from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES
from phybench_v2.labs.render import update_stations
from tools.repository.check_p0_scenes import check


def verify(directory):
    report = check(directory)
    with tempfile.TemporaryDirectory(dir="runs") as tmp:
        for key, layout in SHARED_LAB_SCENES.items():
            stage = Usd.Stage.CreateInMemory()
            stage.GetRootLayer().subLayerPaths = [str((directory / (key + ".usdc")).resolve())]
            bench = CircuitBench(stage, "/World/Console", texture_dir=Path(tmp).resolve())
            UsdGeom.Xformable(stage.GetPrimAtPath(bench.bench_path)).ClearXformOpOrder()
            data = {s.instrument_id: {"value": i+1} for i, s in enumerate(layout.stations)}
            update_stations(bench, key, data, layout.stations[0].instrument_id)
            for name in data:
                path = f"{bench.bench_path}/Station_{name}/Display"
                mesh = stage.GetPrimAtPath(path)
                if not mesh or not mesh.IsA(UsdGeom.Mesh):
                    raise RuntimeError(path)
                material, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
                if not material:
                    raise RuntimeError("unbound display " + name)
                texture = UsdShade.Shader.Get(stage, str(material.GetPath()) + "/Texture")
                asset = texture.GetInput("file").Get()
                if not asset or not Path(asset.path).is_file():
                    raise RuntimeError("missing instrument texture " + name)
            report[key]["bound_displays"] = len(data)
    return report


if __name__ == "__main__":
    print(json.dumps(verify(Path("runs/p0-scenes")), indent=2))
