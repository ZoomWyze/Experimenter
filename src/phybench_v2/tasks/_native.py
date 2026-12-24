"""Host-side transaction boundary for native prototypes."""

from __future__ import annotations

import copy
from uuid import uuid4


class NativeLab:
    def _init_identity(self, episode_id: str | None) -> None:
        # Host labels may include difficulty, seed or a user-supplied run name.
        # Public locators must be opaque even when two runs share that label.
        self.episode_id = episode_id or uuid4().hex
        self._receipt_namespace = uuid4().hex

    def _event_id(self, acquisition: int) -> str:
        return f"{self._receipt_namespace}:e{acquisition:03d}"

    def _atomic(self, operation, *, materials=False):
        """Roll back external resources when the kernel cannot commit the event."""
        names = ["tracker", "_reading_ids", "_anomaly_targets"]
        if materials:
            names.append("ledger")
        resources = {name: getattr(self, name) for name in names}
        snapshots = copy.deepcopy(resources)
        committed = False
        try:
            response = operation()
            committed = response["success"]
            return response
        finally:
            if not committed:
                # Restore in place so an existing host reference also sees rollback.
                for name, resource in resources.items():
                    snapshot = snapshots[name]
                    if isinstance(resource, set):
                        resource.clear()
                        resource.update(snapshot)
                    else:
                        vars(resource).clear()
                        vars(resource).update(vars(snapshot))

    def _acquisition(self, name, operation, duration, *, materials=False):
        return self._atomic(lambda: self.kernel.run_action(
            name, operation, is_acquisition=True, advance_clock_s=duration
        ), materials=materials)

    def _invalid_action(self, name):
        def reject(_state):
            raise ValueError("invalid action arguments")
        return self.kernel.run_action(name, reject)
