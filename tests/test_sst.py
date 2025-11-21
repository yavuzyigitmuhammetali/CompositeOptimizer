import unittest
import numpy as np
from core.sst import SST, calculate_drop_penalty
from core.dna import PLY_0, PLY_90

class TestSST(unittest.TestCase):

    def test_sst_structure(self):
        # Create SST for 2 panels, max 10 plies
        sst = SST(num_panels=2, guide_ply_count=10)

        # Set Guide: All 0s
        sst.guide_stack[:] = PLY_0

        # Panel 0: Keep all (10 plies)
        # Panel 1: Drop last 2 (8 plies) -> Indices 0-7 kept
        sst.set_drop_pattern(1, range(8))

        stack_0 = sst.get_panel_stack(0)
        stack_1 = sst.get_panel_stack(1)

        self.assertEqual(len(stack_0), 10)
        self.assertEqual(len(stack_1), 8)

    def test_blending_penalty(self):
        # Case 1: Perfect Blending (Spaced drops)
        # Drops at index 5 and 9 (Distance 4 > min 3)
        mask_a = np.ones(10, dtype=bool)
        mask_b = np.ones(10, dtype=bool)
        mask_b[5] = False
        mask_b[9] = False

        cost_good = calculate_drop_penalty(mask_a, mask_b, min_spacing=3)
        # Cost = 2 drops * 1.0 = 2.0
        self.assertEqual(cost_good, 2.0)

        # Case 2: Bad Blending (Clustered)
        # Drops at index 5 and 6 (Distance 1 < min 3)
        mask_c = np.ones(10, dtype=bool)
        mask_c[5] = False
        mask_c[6] = False

        cost_bad = calculate_drop_penalty(mask_a, mask_c, min_spacing=3)
        # Cost = 2.0 + 50.0 penalty
        self.assertEqual(cost_bad, 52.0)

if __name__ == '__main__':
    unittest.main()
