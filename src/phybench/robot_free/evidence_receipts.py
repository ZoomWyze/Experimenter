"""Opt-in evidence receipts for successful instrument captures and CPU display oracles."""


def delivered_views(observation):
    views = set()
    if not isinstance(observation, dict): return views
    if observation.get('image_path'):
        views.add(observation.get('view') or observation.get('camera'))
    for frame in observation.get('frames', []):
        if isinstance(frame, dict) and frame.get('image_path'):
            views.add(frame.get('view') or frame.get('camera'))
    return views


def mark(lab, identifiers):
    if not hasattr(lab, '_evidence_receipts'): lab._evidence_receipts = set()
    lab._evidence_receipts.update(identifiers)


def received(lab, identifier):
    return not lab.visual_only or identifier in getattr(lab, '_evidence_receipts', set())


class MeasuredEvidenceReceipts:
    def on_capture_prepared(self, name, arguments, observation):
        """Bind each captured image to the readings current at capture time."""
        import copy
        from pathlib import Path
        frames = [observation, *observation.get('frames', [])]
        captures = []
        for frame in frames:
            if not isinstance(frame, dict) or not frame.get('image_path'):
                continue
            view = frame.get('view') or frame.get('camera')
            ids = [r['reading_id'] for r in self._latest.values()
                   if self.measurement_views[r['instrument']] == view]
            captures.append((str(Path(frame['image_path']).resolve()), ids))
        self._prepared_measured_capture = (name, copy.deepcopy(arguments), captures)

    def on_model_images_selected(self, name, arguments, selected_images):
        """Queue only captured readings for images selected for model input."""
        from pathlib import Path
        pending = getattr(self, '_prepared_measured_capture', None)
        self._prepared_measured_capture = None
        if pending is None or pending[0] != name or pending[1] != arguments:
            return
        selected = {str(Path(frame['image_path']).resolve()) for frame in selected_images
                    if isinstance(frame, dict) and frame.get('image_path')}
        queued = getattr(self, '_queued_measured_receipts', set())
        queued.update(rid for path, ids in pending[2] if path in selected for rid in ids)
        self._queued_measured_receipts = queued

    def on_model_inputs_delivered(self):
        """Commit queued receipts only after a successful model input round."""
        queued = getattr(self, '_queued_measured_receipts', set())
        self._queued_measured_receipts = set()
        if getattr(self, '_submitted_answer', None) is None:
            mark(self, queued)

    def on_capture_succeeded(self, name, arguments, observation):
        views = delivered_views(observation)
        mark(self, [r['reading_id'] for r in self._latest.values()
                    if self.measurement_views[r['instrument']] in views])

    def reference_readings(self):
        """Privileged CPU oracle, explicitly not a real pixel-reading receipt."""
        rows = super().reference_readings()
        mark(self, [r['reading_id'] for r in rows])
        return rows
