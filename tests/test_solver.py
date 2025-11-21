import unittest
import numpy as np
from solver.construct import StackBuilder
from solver.repair import repair_contiguity_lamarckian, repair_damtol_lamarckian
from core.dna import PLY_0, PLY_90, PLY_45, check_contiguity_fast, get_symmetry_mirror

class TestSolverEngine(unittest.TestCase):

    def test_smart_seed_generation(self):
        # Request: 20x0, 20x90, 10x45, 10x-45 -> Total 60
        counts = {0: 20, 90: 20, 45: 10, -45: 10}
        seed = StackBuilder.generate_smart_seed(counts)

        self.assertEqual(len(seed), 60)
        # Check Symmetry (Manual check of first vs last)
        self.assertEqual(seed[0], seed[-1])
        self.assertEqual(seed[10], seed[-11])

    def test_repair_contiguity(self):
        # Create a broken stack: [0, 0, 0, 0, 0, 0] (Symmetric)
        # Limit 2.
        broken_half = np.array([PLY_0, PLY_0, PLY_0], dtype=np.int8)
        full = get_symmetry_mirror(broken_half) # [0,0,0,0,0,0]

        # Verify it is broken
        self.assertFalse(check_contiguity_fast(full, 2))

        # REPAIR
        repaired = repair_contiguity_lamarckian(full, 2)

        # Verify it is fixed
        self.assertTrue(check_contiguity_fast(repaired, 2))
        # Verify Symmetry holds
        self.assertEqual(repaired[0], repaired[-1])

    def test_repair_damtol(self):
        # Create stack starting with 0
        broken_half = np.array([PLY_0, PLY_90, PLY_45], dtype=np.int8)
        full = get_symmetry_mirror(broken_half) # [0, 90, 45, 45, 90, 0]

        self.assertEqual(full[0], PLY_0)

        # REPAIR
        repaired = repair_damtol_lamarckian(full)

        # Should now start with 90 (nearest non-0)
        self.assertNotEqual(repaired[0], PLY_0)
        self.assertEqual(repaired[0], PLY_90)
        # And symmetry
        self.assertEqual(repaired[-1], repaired[0])

if __name__ == '__main__':
    unittest.main()
