"""Public-display polynomial correction; visual path is a privileged display oracle."""
import numpy as np
from scipy.optimize import brentq
from .robot_free import classify_fault
REPEATS=9
BUFFER_ORDER=('buffer_4','buffer_6','buffer_8','buffer_10')
def reference_solve(lab):
    def sample(solution):
        values=[]
        for _ in range(REPEATS):
            response=lab.measure(solution)
            if not response['success']:raise RuntimeError(response['message'])
            rows=lab.reference_readings()[-1:] if lab.visual_only else response['observation']['readings']
            values.append(rows[0]['value'])
        return float(np.median(values))
    standards=lab.public_setup()['solutions']
    y=[sample(s) for s in BUFFER_ORDER]
    coefficients=np.polynomial.polynomial.polyfit([standards[s]-7 for s in BUFFER_ORDER],y,3).tolist()
    target=sample('sample')
    def response(ph):return float(np.polynomial.polynomial.polyval(ph-7,coefficients))
    # Quantization/interpolation roundoff can place an endpoint sample just
    # outside the fitted indicated range. Project the monotone inverse onto the
    # public domain; do not widen the scientific sample tolerance.
    corrected=4. if target<=response(4.) else 10. if target>=response(10.) else brentq(lambda x:response(x)-target,4.,10.)
    fault='nonlinear_response' if abs(coefficients[2])>.01 or abs(coefficients[3])>.002 else classify_fault(coefficients[0]-7,coefficients[1])
    return lab.submit(fault,coefficients,float(corrected))
