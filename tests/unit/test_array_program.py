"""Bounds and legacy isolation for the opt-in array arithmetic interpreter."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from phybench.core.array_program import ArrayProgram
from phybench.core.response_expression import Program


class ArrayArithmeticTests(unittest.TestCase):
    def evaluate(self,expression,constants=None):
        return ArrayProgram(dict(constants=constants or {},outputs={'out':expression}),()).run({})['out']

    def test_fourier_normalization_and_inverse(self):
        got=self.evaluate('real(ifft2(fft2([[1,2],[3,4]],[2,2])))')
        np.testing.assert_allclose(got,[[1,2],[3,4]])
        self.assertAlmostEqual(float(self.evaluate('sum(abs(fft2([[1,2],[3,4]],[2,2]))**2)')),30.)

    def test_user_defined_optimization_and_gradient(self):
        got=self.evaluate('minimize(lambda x: sum((x-[2,3])**2),[0,0],[[-5,5],[-5,5]],50,lambda x: 2*(x-[2,3]))')
        np.testing.assert_allclose(got,[2,3],atol=1e-7)
        got=self.evaluate('least_squares(lambda x: [x[0]*2-4,x[1]-3],[0,0],[[-5,5],[-5,5]],50)')
        np.testing.assert_allclose(got,[2,3],atol=1e-7)

    def test_ode_rk4_and_eigvalsh(self):
        traj=self.evaluate('ode_rk4(lambda t, y: [-0.5*y[0]], [2.0], [0.0, 0.5, 1.0, 1.5, 2.0])')
        np.testing.assert_allclose(traj[:,0], 2.0*np.exp(-0.5*np.array([0.0, 0.5, 1.0, 1.5, 2.0])), atol=1e-4)
        eigs=self.evaluate('eigvalsh([[2.0, 1.0], [1.0, 2.0]])')
        np.testing.assert_allclose(eigs, [1.0, 3.0], atol=1e-10)

    def test_mutation_helpers_cannot_change_constants(self):
        program=ArrayProgram(dict(constants={'a':[1,2,3]},steps=[{'name':'b','expression':'put(a,[0],[99])'}],outputs={'a':'a','b':'b'}),())
        result=program.run({})
        np.testing.assert_array_equal(result['a'],[1,2,3])
        np.testing.assert_array_equal(result['b'],[99,2,3])
        np.testing.assert_array_equal(self.evaluate('scatter_add([0,0,0],[1,1],[2,3])'),[0,5,0])

    def test_scatter_preserves_complex_and_fractional_values(self):
        np.testing.assert_allclose(self.evaluate('imag(scatter_add([0,0],[1,1],[1j,2j]))'), [0, 3])
        np.testing.assert_allclose(self.evaluate('real(scatter_add([0,0],[1],[0.5]))'), [0, 0.5])
        np.testing.assert_allclose(self.evaluate('imag(put([0,0],[1],[2j]))'), [0, 2])
        np.testing.assert_allclose(self.evaluate('put([0,0],[1],[0.5])'), [0, 0.5])

    def test_new_functions_are_unavailable_to_legacy_programs(self):
        with self.assertRaises(ValueError):Program({'outputs':{'out':'fft2([[1]])'}},())
        self.assertEqual(Program({'outputs':{'out':'sum([1,2])'}},()).run({})['out'],3)

    def test_array_allocation_and_unsafe_language_rejected(self):
        for expression in ('zeros([200,200])','fft2([[1]],[200,200])','kron(ones([129]),ones([129]))',
                           '__import__(1)','[1].__class__','take([1,2],[1.5],0)',
                           'least_squares(lambda x:x,[0],[[0,0]],10)','minimize(lambda x:x,[0],[[0,1]],1000)'):
            with self.subTest(expression=expression),self.assertRaises((ValueError,TypeError)):
                self.evaluate(expression)




if __name__=='__main__':unittest.main()
