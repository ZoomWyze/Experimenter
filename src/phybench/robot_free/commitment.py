"""Explicit irreversible commitments, separate from revisable lab hypotheses."""
import copy

from phybench.core.predictions import parse_prediction
from .measured_lab import MeasuredLab


class ExplicitCommitmentLab(MeasuredLab):
    prediction_tool = "commit_prediction"
    prediction_fields = ()
    prediction_text_fields = ()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._locked_prediction = None

    def commitment_preconditions(self):
        """Public operation-phase legality only; evidence is evaluated offline."""
        raise NotImplementedError

    def commit_prediction(self, prediction, statement=""):
        def action():
            if self._locked_prediction is not None:
                raise ValueError("prediction already locked; it cannot be replaced")
            value = parse_prediction(prediction, self.prediction_fields,
                                     text_fields=self.prediction_text_fields)
            if value is None:
                raise ValueError("prediction must be JSON with exactly these finite fields: "
                                 + ", ".join(self.prediction_fields))
            checks = self.commitment_preconditions()
            missing = [name for name, passed in checks.items() if not passed]
            if missing:
                raise ValueError("prediction not locked; commitment phase is closed")
            self._locked_prediction = copy.deepcopy(value)
            return {"locked": True, "prediction": copy.deepcopy(value),
                    "correctness_checked": False,
                    "message": "Commitment recorded before intervention; accuracy is evaluated only at submission."}
        return self._operation("commit_prediction", {"statement": statement, "prediction": prediction}, action)

    def help(self):
        result = super().help()
        if result.get("success"):
            observation = result["observation"]
            observation["commitment"] = {
                "tool": self.prediction_tool, "fields": list(self.prediction_fields),
                "exploration": "state_hypothesis is revisable and never locks a prediction, even when JSON is used.",
                "policy": "Call commit_prediction after collecting diagnostic evidence and before intervention. "
                          "Rejected requests do not lock; the first accepted commitment is irreversible.",
            }
            # Keep the delivered observation and audit event identical.
            self._transcript[-1]["observation"] = copy.deepcopy(observation)
        return result
