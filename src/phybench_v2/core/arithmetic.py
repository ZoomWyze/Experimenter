"""Bounded calculation from caller-provided data without access to lab state."""
import numpy as np

from .array_program import ArrayProgram


def calculate(program):
    try:
        values = ArrayProgram(program, ()).run({})
        output = {}
        for key, value in values.items():
            a = np.asarray(value)
            if np.iscomplexobj(a):
                raise ValueError('Return real and imaginary parts separately.')
            output[key] = a.tolist()
        return {'outputs': output}
    except (ValueError, TypeError, IndexError, ArithmeticError, RecursionError) as exc:
        raise ValueError('Invalid arithmetic program: ' + str(exc)) from None
