"""Task-owned fitted-reference adapter."""
import numpy as np

def reference_fitted(answer, lab, task_encoder):
    return task_encoder()(answer)
