import unittest
from native.multisource import MultiSourceEffect, ShaderSpec
A=[[(255,0,0,255),(0,0,255,255)]]
B=[[(0,255,0,255),(255,255,255,128)]]
class MultiSourceTests(unittest.TestCase):
    def test_mix_and_multiply(self):
        self.assertEqual(MultiSourceEffect("mix",0.5).render(A,B)[0][0],(128,128,0,255))
        self.assertEqual(MultiSourceEffect("multiply").render(A,B)[0][0],(0,0,0,255))
    def test_alpha_over_and_offset(self):
        out=MultiSourceEffect("alpha_over",offset=(1,0)).render(A,B)
        self.assertEqual(out[0][0],(255,0,0,255))  # B shifted away
    def test_shader_spec(self):
        self.assertEqual(ShaderSpec("blend").validate(),[])
        self.assertTrue(ShaderSpec("nope").validate())
        self.assertTrue(ShaderSpec(source="void main(){}").validate())
