"""Opt-in observation adapter with bounded arithmetic and delivered-image sampling."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import numpy as np
from PIL import Image

from phybench.core.array_program import ArrayProgram, ARRAY_HELP
from phybench.core.response_expression import LANGUAGE_HELP
from .research_lab import ResearchLab


class ArrayLab(ResearchLab):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._delivered_images = {}

    def _record_acquisition(self, values, conditions, bad_quantities):
        """Consume already quantized/perturbed science displays; no second fault RNG."""
        event_id = f"e{len(self.events):04d}"
        first = len(self._displayed)
        bad = set(bad_quantities)
        for name, value, unit in values:
            row = self._record(name, float(value), unit, event_id=event_id, **conditions)
            if name in bad:
                self._fault_targets.append({"observation": {"reading_id": row["reading_id"]}, "quantity": name})
        self.events.append({"event_id": event_id, "conditions": copy.deepcopy(conditions),
                            "reading_ids": [r["reading_id"] for r in self._displayed[first:]]})
        self._acquisitions += 1
        return {"event_id": event_id, **conditions}

    @staticmethod
    def arithmetic_help():
        return LANGUAGE_HELP.replace("No apparatus, fitting, specimen access", "No apparatus or specimen access") + " " + ARRAY_HELP

    def calculate(self, program, image_samples=None):
        """Evaluate only user arithmetic and pixels from this session's delivered frames."""
        return self._operation("calculate", {"program": program, "image_samples": image_samples},
                               lambda: {"outputs": self._calculate_outputs(program, image_samples)})

    def _calculate_outputs(self, program, image_samples, variables=None):
        samples = [] if image_samples is None else image_samples
        if not isinstance(samples, list) or len(samples) > 16:
            raise ValueError("image_samples must contain at most sixteen delivered image selections.")
        inputs = dict(variables or {})
        for index, sample in enumerate(samples):
            name = f"image{index}"
            if name in inputs:
                raise ValueError("Use different names for image samples and other inputs.")
            inputs[name] = self._sample_image(sample)
        try:
            outputs = ArrayProgram(program, tuple(inputs)).run(inputs)
            normalized = {}
            for name, value in outputs.items():
                array = np.asarray(value)
                if np.iscomplexobj(array):
                    raise ValueError("Return real and imaginary components as separate real outputs.")
                normalized[name] = array.tolist()
            return normalized
        except (ValueError, TypeError, IndexError, ArithmeticError, RecursionError) as exc:
            raise ValueError("Invalid arithmetic program: " + str(exc)) from None

    def frame_catalog(self):
        return self._operation("frame_catalog", {}, lambda: {"frames": [
            {"frame_id": key, "width": row["size"][0], "height": row["size"][1], "sha256": row["sha256"]}
            for key, row in self._delivered_images.items()]})

    def on_model_images_selected(self, name, arguments, selected_images):
        allowed = (Path(self.output_dir)/"frames").resolve()
        for row in selected_images:
            try:
                path = Path(row["image_path"]).resolve(strict=True)
                path.relative_to(allowed)
                if path.stat().st_size > 32*1024*1024:
                    continue
                data = path.read_bytes()
                with Image.open(path) as picture:
                    if picture.format != "PNG" or picture.width*picture.height > 16_000_000:
                        continue
                    size = picture.size
                digest = hashlib.sha256(data).hexdigest()
                frame_id = "f"+digest[:20]
                self._delivered_images[frame_id] = {"path": path, "sha256": digest, "size": size}
            except (OSError, ValueError, KeyError):
                continue

    def _sample_image(self, selection):
        if not isinstance(selection, dict) or set(selection) != {"frame_id", "rectangle", "rows", "columns"}:
            raise ValueError("Image selection requires frame_id, rectangle, rows and columns.")
        if selection["frame_id"] not in self._delivered_images:
            raise ValueError("Select a frame from the delivered frame catalog.")
        row = self._delivered_images[selection["frame_id"]]
        rect = selection["rectangle"]
        count_y, count_x = selection["rows"], selection["columns"]
        if (not isinstance(rect, list) or len(rect) != 4 or any(type(v) is not int for v in rect)
                or type(count_y) is not int or type(count_x) is not int
                or not 1 <= count_y <= 64 or not 1 <= count_x <= 64):
            raise ValueError("Use integer crop coordinates and 1..64 sample rows/columns.")
        x, y, width, height = rect
        if min(x, y) < 0 or min(width, height) < 1 or x+width > row["size"][0] or y+height > row["size"][1]:
            raise ValueError("Image crop is outside the delivered frame.")
        path = row["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Delivered image content has changed.")
        with Image.open(path) as picture:
            pixels = np.asarray(picture.convert("RGB"))
        xs = np.minimum(x+width-1, x+((np.arange(count_x)+.5)*width/count_x).astype(int))
        ys = np.minimum(y+height-1, y+((np.arange(count_y)+.5)*height/count_y).astype(int))
        return pixels[ys[:, None], xs[None, :]].astype(float)

    def preview_model(self, response_model, inputs):
        def action():
            if not isinstance(inputs, dict):
                raise ValueError("inputs must be an object of declared public variables.")
            try:
                outputs = ArrayProgram(response_model, self.response_inputs).run(inputs)
                if any(np.iscomplexobj(v) for v in outputs.values()):
                    raise ValueError("Return finite real output components.")
                return {"outputs": {k: np.asarray(v).tolist() for k, v in outputs.items()}}
            except (ValueError, TypeError, IndexError, ArithmeticError) as exc:
                raise ValueError("Invalid supplied model: "+str(exc)) from None
        return self._operation("preview_model", {"response_model": response_model, "inputs": inputs}, action)


class ArrayDisplayReference:
    """Explicit CPU display oracle; automatic capture requires no extra observe call."""
    def __init__(self, lab, decode_readings=None):
        self.lab, self.questioned = lab, []
        self.decode_readings = decode_readings

    def repeat(self, operation, **kwargs):
        from .research_lab import checked
        groups=[]
        for _ in range(3):
            receipt=checked(getattr(self.lab,operation)(**kwargs))
            if self.lab.visual_only:
                self.lab._display_oracle=True
                rows=[r for r in self.lab.reference_readings() if r["event_id"]==receipt["event_id"]]
            else:rows=self.decode_readings(receipt) if self.decode_readings else receipt["readings"]
            groups.append(rows)
        median=np.median([[r["value"] for r in rows] for rows in groups],axis=0)
        for rows in groups:
            for row,value in zip(rows,median):
                if row["value"] != float(value):
                    self.questioned.append({"observation":{"reading_id":row["reading_id"]},"quantity":row["instrument"]})
        return {r["instrument"]:float(v) for r,v in zip(groups[0],median)}

    def submit(self,**answer):
        from .research_lab import checked
        from .isolation import public_tools,dispatch
        review={"status":"questioned" if self.questioned else "consistent","readings":self.questioned}
        return checked(dispatch(public_tools(self.lab),dict(name="submit",args=[],kwargs={**answer,"observation_review":review})))
