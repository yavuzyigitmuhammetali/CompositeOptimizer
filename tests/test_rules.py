import unittest
from core.rules import RuleConfig, InputValidator

class TestRuleEngine(unittest.TestCase):

    def setUp(self):
        self.config = RuleConfig() # Default settings

    def test_valid_input(self):
        # 40 plies, balanced, symmetric, enough distribution
        counts = {0: 10, 90: 10, 45: 10, -45: 10}
        valid, errors = InputValidator.validate_feasibility(counts, self.config)
        self.assertTrue(valid)
        self.assertEqual(len(errors), 0)

    def test_symmetry_fail(self):
        # 41 plies (Odd) -> Should fail
        counts = {0: 11, 90: 10, 45: 10, -45: 10}
        valid, errors = InputValidator.validate_feasibility(counts, self.config)
        self.assertFalse(valid)
        self.assertIn("Symmetry Violation", errors[0])

    def test_balance_fail(self):
        # Unequal 45s
        counts = {0: 10, 90: 10, 45: 12, -45: 8}
        valid, errors = InputValidator.validate_feasibility(counts, self.config)
        self.assertFalse(valid)
        self.assertIn("Balance Violation", errors[0])

    def test_ten_percent_fail(self):
        # Only 2 plies of 90 (Assume total 40 -> needs 4)
        counts = {0: 18, 90: 2, 45: 10, -45: 10}
        valid, errors = InputValidator.validate_feasibility(counts, self.config)
        self.assertFalse(valid)
        self.assertTrue(any("Not enough 90°" in e for e in errors))

    def test_impossible_contiguity(self):
        # THE PIGEONHOLE TEST
        # 50 plies total. 48 are 0°, 2 are 90°. Max contiguity 3.
        # Separators: 2. Max slots: 3. Max capacity: 3 * 3 = 9.
        # 48 > 9 -> Impossible.
        counts = {0: 48, 90: 2, 45: 0, -45: 0}
        valid, errors = InputValidator.validate_feasibility(counts, self.config)
        self.assertFalse(valid)
        self.assertTrue(any("Contiguity Impossible" in e for e in errors))

if __name__ == '__main__':
    unittest.main()
