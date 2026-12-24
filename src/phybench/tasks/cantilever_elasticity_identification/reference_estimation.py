"""Task-owned fitted-reference adapter."""
import numpy as np

def reference_fitted(answer, lab, task_encoder):
    geometry = [row['value'] for row in lab.reference_readings() if row['instrument'] == 'thickness_mm']
    return task_encoder()({**answer, 'thickness_mm': float(np.median(geometry))})
