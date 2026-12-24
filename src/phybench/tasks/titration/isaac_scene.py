"""Task-owned Isaac scene for the acid-base titration bench."""

from __future__ import annotations

import hashlib
import os
import tempfile
import time
from pathlib import Path
from typing import Any

from .assets import TitrationBench, beaker_liquid_height  # noqa: F401  (pxr is available inside Kit)
from .readout_assets import TitrationReadoutBench
from .textures import TEXTURE_VERSION, reagent_label

DROP_FALL_S = 0.45
STIR_DEG_PER_S = 540.0


def configure_renderer() -> None:
    """Enable partial-coverage cutouts used by the real-time liquid materials."""

    try:
        import carb

        settings = carb.settings.get_settings()
        settings.set("/rtx/raytracing/fractionalCutoutOpacity", True)
        settings.set("/rtx/translucency/enabled", True)
    except Exception as exc:  # pragma: no cover - only inside Kit
        print(f"[phybench-titration] renderer settings unavailable: {type(exc).__name__}: {exc}", flush=True)


def relabelled_bench(name: str, labels: dict[str, tuple[str, list[str], tuple[int, int, int]]]) -> type[TitrationBench]:
    """Return a TitrationBench whose reagent labels are replaced.

    ``labels`` maps a bench label key (``unknown``, ``naoh``, ``phenolphthalein``, ``methyl_orange``,
    ``bromothymol_blue``, ``water``) to ``(title, lines, accent_rgb)``. Label PNGs are rendered on
    first use inside the runtime, so they share the container's fonts with every other texture.
    """

    class RelabelledBench(TitrationBench):
        def __init__(self, stage, root_path: str, **kwargs):
            super().__init__(stage, root_path, **kwargs)
            supplied_directory = kwargs.get('texture_dir')
            directory = (Path(supplied_directory) if supplied_directory is not None else
                         Path(tempfile.gettempdir()) / f"phybench_{name}_textures")
            directory.mkdir(parents=True, exist_ok=True)
            replaced = {}
            for key, (title, lines, accent) in labels.items():
                digest = hashlib.sha1(repr((TEXTURE_VERSION, title, lines, accent)).encode()).hexdigest()[:10]
                path = directory / f"label_{key}_{digest}.png"
                if not path.is_file():
                    reagent_label(path, title, list(lines), accent=tuple(accent))
                replaced[f"label_{key}"] = path
            # Materials resolve texture paths lazily in build(), so swapping the entries here is enough.
            self.texture_files = {**self.texture_files, **replaced}

    RelabelledBench.__name__ = f"{name.title().replace('_', '')}Bench"
    return RelabelledBench


class TitrationIsaacScene:
    """Authored glassware and instruments synchronized from private lab state."""

    task_id = "titration"
    # Subclasses that reuse the bench with other reagents swap this class.
    bench_class = TitrationReadoutBench

    def __init__(self, context):
        self.context = context
        self.root_path = context.root(self.task_id)
        configure_renderer()
        quality = os.environ.get("PHYBENCH_TITRATION_RENDER_QUALITY", "realtime").strip().lower() or "realtime"
        self.bench = self.bench_class(context.stage, self.root_path, quality=quality).build()
        self.overview_camera = tuple(self.bench.camera_view("overview"))
        self._state: dict[str, Any] = {}
        self._addition_key = None
        self._drops_remaining = 0
        self._drop_started = None
        self._last_update = time.monotonic()
        self.reset()

    def reset(self) -> None:
        self._state = {}
        self._addition_key = None
        self._drops_remaining = 0
        self._drop_started = None
        self.bench.set_burette_level(0.0)
        self.bench.set_solution(0.0, (0.97, 0.985, 1.0), 0.0)
        self.bench.set_ph_display(None)
        self.bench.set_drop(None)

    def sync(self, scene_state: dict[str, Any]) -> None:
        if not scene_state or not scene_state.get("has_sample"):
            self.reset()
            return
        self._state = dict(scene_state)
        self.bench.set_burette_level(float(scene_state.get("burette_level_ml") or 0.0))
        self.bench.set_solution(
            float(scene_state.get("beaker_volume_ml") or 0.0),
            scene_state.get("solution_rgb") or (0.97, 0.985, 1.0),
            float(scene_state.get("solution_strength") or 0.0),
        )
        self.bench.set_ph_display(scene_state.get("ph_display"))
        key = (scene_state.get("sample_id"), scene_state.get("addition"))
        if key != self._addition_key:
            self._addition_key = key
            requested = float(scene_state.get("last_requested_ml") or 0.0)
            # A short visible drip train; large additions are shown as a stream of drops.
            self._drops_remaining = 0 if not scene_state.get("addition") else max(1, min(8, int(round(requested / 0.05))))
            self._drop_started = time.monotonic() if self._drops_remaining else None

    def apply_tool(self, name, arguments, result, scene_state) -> None:
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self, view: str):
        return self.bench.camera_view(view)

    def update_animation(self) -> None:
        now = time.monotonic()
        dt = min(0.2, now - self._last_update)
        self._last_update = now
        if self._state.get("has_sample"):
            self.bench.set_stir_angle(self.bench._stir_angle + STIR_DEG_PER_S * dt)
        if self._drop_started is None:
            return
        fraction = (now - self._drop_started) / DROP_FALL_S
        if fraction >= 1.0:
            self._drops_remaining -= 1
            if self._drops_remaining <= 0:
                self._drop_started = None
                self.bench.set_drop(None)
                return
            self._drop_started = now
            fraction = 0.0
        self.bench.set_drop(fraction, float(self._state.get("beaker_volume_ml") or 75.0))


def create_scene(context):
    return TitrationIsaacScene(context)
