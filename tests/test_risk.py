import unittest
import numpy as np
from risk import allocate,cvar,scenarios
class RiskTests(unittest.TestCase):
    def test_fractional_tail(self):
        self.assertAlmostEqual(cvar([0,10,20],.5),50/3)
    def test_budget_and_optimum(self):
        d=np.array([[10.,0.],[10.,0.],[10.,0.]])
        x=allocate(d,10,.5); np.testing.assert_allclose(x,[10,0],atol=1e-6)
    def test_reproducible(self):
        args=(np.ones(3),np.eye(3),10,7,(1.,.5,.2))
        np.testing.assert_array_equal(scenarios(*args),scenarios(*args))
if __name__=='__main__':unittest.main()
