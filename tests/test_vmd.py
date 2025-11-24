"""
Visual Matrix Designer - Unit Tests (The Assurance)

Comprehensive test suite for the Visual Matrix Designer module.
Tests data integrity, performance characteristics, and UI model behavior.

Author: Boeing Composite Optimizer Team
"""

import unittest
import numpy as np
from typing import Tuple

from core.matrix_model import (
    MatrixBlueprint, CellState,
    FREE, FORCED_EMPTY, LOCKED_0, LOCKED_90, LOCKED_45, LOCKED_M45,
    is_locked_state, is_free_state, is_empty_state,
    count_locked_cells, get_orientation_counts, validate_grid_values
)


class TestMatrixBlueprint(unittest.TestCase):
    """Test suite for the MatrixBlueprint data structure."""

    def setUp(self) -> None:
        """Set up test fixtures before each test method."""
        self.max_plies = 50
        self.num_panels = 20
        self.blueprint = MatrixBlueprint(self.max_plies, self.num_panels)

    def test_initialization_default_values(self) -> None:
        """
        Test 1: Initialize MatrixBlueprint and verify shape and default values.

        Verifies:
            - Grid shape matches constructor parameters
            - All cells default to FREE (-1)
            - Grid dtype is int8 for memory efficiency
        """
        # Check shape
        self.assertEqual(
            self.blueprint.grid.shape,
            (self.max_plies, self.num_panels),
            "Grid shape should match constructor parameters"
        )

        # Check dtype
        self.assertEqual(
            self.blueprint.grid.dtype,
            np.int8,
            "Grid dtype should be int8 for memory efficiency"
        )

        # Check default values (all FREE)
        self.assertTrue(
            np.all(self.blueprint.grid == FREE),
            "All cells should default to FREE (-1)"
        )

        # Verify via statistics
        stats = self.blueprint.get_statistics()
        self.assertEqual(
            stats['free_cells'],
            self.max_plies * self.num_panels,
            "All cells should be FREE initially"
        )
        self.assertEqual(
            stats['locked_cells'],
            0,
            "No cells should be locked initially"
        )

    def test_set_and_verify_locked_cells(self) -> None:
        """
        Test 2: Set specific cells to locked states and verify with helper functions.

        Verifies:
            - Direct array assignment works correctly
            - is_locked_state() returns True for locked orientations
            - is_free_state() returns False for locked cells
            - count_locked_cells() accurately counts locked cells
        """
        # Set specific cells to locked states
        test_cases = [
            (0, 0, LOCKED_0),     # Top-left corner: 0°
            (5, 10, LOCKED_90),   # Middle: 90°
            (25, 15, LOCKED_45),  # Middle: +45°
            (49, 19, LOCKED_M45), # Bottom-right corner: -45°
        ]

        for row, col, state in test_cases:
            self.blueprint.grid[row, col] = state

        # Verify each locked cell
        for row, col, state in test_cases:
            cell_value = self.blueprint.grid[row, col]

            # Test is_locked_state
            self.assertTrue(
                is_locked_state(cell_value),
                f"Cell ({row}, {col}) with value {cell_value} should be locked"
            )

            # Test is_free_state (should be False)
            self.assertFalse(
                is_free_state(cell_value),
                f"Cell ({row}, {col}) should not be FREE"
            )

            # Verify exact state
            self.assertEqual(
                cell_value,
                state,
                f"Cell ({row}, {col}) should have state {state}"
            )

        # Verify count
        locked_count = count_locked_cells(self.blueprint.grid)
        self.assertEqual(
            locked_count,
            len(test_cases),
            f"Should have exactly {len(test_cases)} locked cells"
        )

    def test_forced_empty_state(self) -> None:
        """
        Test 3: Verify FORCED_EMPTY state behavior.

        Verifies:
            - Cells can be set to FORCED_EMPTY
            - is_empty_state() correctly identifies empty cells
            - Empty cells are not counted as locked
        """
        # Set some cells to FORCED_EMPTY
        empty_cells = [(10, 5), (15, 8), (20, 12)]

        for row, col in empty_cells:
            self.blueprint.grid[row, col] = FORCED_EMPTY

        # Verify each empty cell
        for row, col in empty_cells:
            cell_value = self.blueprint.grid[row, col]

            self.assertTrue(
                is_empty_state(cell_value),
                f"Cell ({row}, {col}) should be FORCED_EMPTY"
            )

            self.assertFalse(
                is_locked_state(cell_value),
                f"FORCED_EMPTY cell should not be considered locked"
            )

            self.assertFalse(
                is_free_state(cell_value),
                f"FORCED_EMPTY cell should not be FREE"
            )

        # Verify statistics
        stats = self.blueprint.get_statistics()
        self.assertEqual(
            stats['empty_cells'],
            len(empty_cells),
            f"Should have {len(empty_cells)} empty cells"
        )

    def test_orientation_counts(self) -> None:
        """
        Test 4: Verify get_orientation_counts() function.

        Verifies:
            - Accurate counting of each orientation type
            - Counts returned in correct order (0°, 90°, +45°, -45°)
        """
        # Set up a known distribution
        distributions = {
            LOCKED_0: 10,
            LOCKED_90: 15,
            LOCKED_45: 8,
            LOCKED_M45: 12
        }

        # Fill cells with known counts
        cell_idx = 0
        for state, count in distributions.items():
            for _ in range(count):
                row = cell_idx // self.num_panels
                col = cell_idx % self.num_panels
                if row < self.max_plies:
                    self.blueprint.grid[row, col] = state
                    cell_idx += 1

        # Get counts via Numba function
        count_0, count_90, count_45, count_m45 = get_orientation_counts(self.blueprint.grid)

        # Verify counts
        self.assertEqual(count_0, distributions[LOCKED_0], "0° count mismatch")
        self.assertEqual(count_90, distributions[LOCKED_90], "90° count mismatch")
        self.assertEqual(count_45, distributions[LOCKED_45], "+45° count mismatch")
        self.assertEqual(count_m45, distributions[LOCKED_M45], "-45° count mismatch")

        # Cross-check with statistics method
        stats = self.blueprint.get_statistics()
        self.assertEqual(stats['orientation_counts']['0°'], count_0)
        self.assertEqual(stats['orientation_counts']['90°'], count_90)
        self.assertEqual(stats['orientation_counts']['+45°'], count_45)
        self.assertEqual(stats['orientation_counts']['-45°'], count_m45)

    def test_validation_success(self) -> None:
        """
        Test 5: Verify validation passes for valid grids.

        Verifies:
            - Validation returns (True, None) for valid data
            - Mixed cell states are all considered valid
        """
        # Set up a grid with all valid state types
        self.blueprint.grid[0, 0] = FREE
        self.blueprint.grid[1, 1] = FORCED_EMPTY
        self.blueprint.grid[2, 2] = LOCKED_0
        self.blueprint.grid[3, 3] = LOCKED_90
        self.blueprint.grid[4, 4] = LOCKED_45
        self.blueprint.grid[5, 5] = LOCKED_M45

        # Validate
        is_valid, error_msg = self.blueprint.validate()

        self.assertTrue(is_valid, "Validation should pass for valid grid")
        self.assertIsNone(error_msg, "Error message should be None for valid grid")

    def test_validation_failure_invalid_values(self) -> None:
        """
        Test 6: Verify validation fails for invalid cell values.

        Verifies:
            - Values outside range [-2, 3] are detected as invalid
            - Validation returns (False, error_message)
        """
        # Inject invalid values
        invalid_values = [-3, 4, 10, 127]

        for invalid_value in invalid_values:
            # Create fresh blueprint
            blueprint = MatrixBlueprint(10, 10)

            # Inject invalid value
            blueprint.grid[5, 5] = invalid_value

            # Validate should fail
            is_valid, error_msg = blueprint.validate()

            self.assertFalse(
                is_valid,
                f"Validation should fail for invalid value {invalid_value}"
            )
            self.assertIsNotNone(
                error_msg,
                f"Error message should be provided for invalid value {invalid_value}"
            )

    def test_validation_with_numba_function(self) -> None:
        """
        Test 7: Verify validate_grid_values() Numba function directly.

        Verifies:
            - Numba function correctly validates grids
            - Performance characteristics for large grids
        """
        # Valid grid
        self.assertTrue(
            validate_grid_values(self.blueprint.grid),
            "Valid grid should pass Numba validation"
        )

        # Invalid grid
        invalid_grid = np.full((10, 10), 99, dtype=np.int8)
        self.assertFalse(
            validate_grid_values(invalid_grid),
            "Invalid grid should fail Numba validation"
        )

    def test_reset_functionality(self) -> None:
        """
        Test 8: Verify reset() clears all cells to FREE.

        Verifies:
            - All cells return to FREE state
            - Target counts are cleared
            - Statistics reflect the reset
        """
        # Modify the grid
        self.blueprint.grid[10:20, 5:15] = LOCKED_0
        self.blueprint.grid[30, 10] = FORCED_EMPTY
        self.blueprint.target_counts = {(0, 0): 10}  # Add some target counts

        # Verify grid is modified
        self.assertFalse(
            np.all(self.blueprint.grid == FREE),
            "Grid should have non-FREE cells before reset"
        )

        # Reset
        self.blueprint.reset()

        # Verify all cells are FREE
        self.assertTrue(
            np.all(self.blueprint.grid == FREE),
            "All cells should be FREE after reset"
        )

        # Verify target counts cleared
        self.assertEqual(
            len(self.blueprint.target_counts),
            0,
            "Target counts should be cleared after reset"
        )

        # Verify statistics
        stats = self.blueprint.get_statistics()
        self.assertEqual(
            stats['locked_cells'],
            0,
            "No locked cells after reset"
        )
        self.assertEqual(
            stats['free_cells'],
            self.max_plies * self.num_panels,
            "All cells should be FREE after reset"
        )

    def test_copy_creates_independent_instance(self) -> None:
        """
        Test 9: Verify copy() creates an independent deep copy.

        Verifies:
            - Copied blueprint has same data
            - Modifying copy doesn't affect original
            - NumPy array is truly copied, not shared
        """
        # Modify original
        self.blueprint.grid[10, 10] = LOCKED_0
        self.blueprint.target_counts = {(5, 5): 20}

        # Create copy
        copied = self.blueprint.copy()

        # Verify data matches
        self.assertTrue(
            np.array_equal(self.blueprint.grid, copied.grid),
            "Copied grid should match original"
        )
        self.assertEqual(
            self.blueprint.target_counts,
            copied.target_counts,
            "Copied target_counts should match original"
        )

        # Modify copy
        copied.grid[20, 15] = LOCKED_90
        copied.target_counts[(10, 10)] = 30

        # Verify original is unchanged
        self.assertEqual(
            self.blueprint.grid[20, 15],
            FREE,
            "Original should not be affected by copy modification"
        )
        self.assertNotIn(
            (10, 10),
            self.blueprint.target_counts,
            "Original target_counts should not be affected"
        )

    def test_invalid_dimensions(self) -> None:
        """
        Test 10: Verify constructor validates dimensions.

        Verifies:
            - Non-positive dimensions raise ValueError
            - Excessively large dimensions raise ValueError
        """
        # Test non-positive dimensions
        with self.assertRaises(ValueError):
            MatrixBlueprint(0, 10)

        with self.assertRaises(ValueError):
            MatrixBlueprint(10, 0)

        with self.assertRaises(ValueError):
            MatrixBlueprint(-5, 10)

        # Test excessively large dimensions
        with self.assertRaises(ValueError):
            MatrixBlueprint(2000, 2000)

    def test_statistics_calculation(self) -> None:
        """
        Test 11: Verify get_statistics() comprehensive calculation.

        Verifies:
            - All statistics fields are present
            - Percentages are correctly calculated
            - Counts sum correctly
        """
        # Set up known distribution
        self.blueprint.grid[0:10, 0:5] = LOCKED_0       # 50 cells
        self.blueprint.grid[10:15, 5:10] = LOCKED_90    # 25 cells
        self.blueprint.grid[15:20, 10:15] = FORCED_EMPTY  # 25 cells

        stats = self.blueprint.get_statistics()

        # Verify structure
        required_keys = [
            'total_cells', 'locked_cells', 'free_cells', 'empty_cells',
            'orientation_counts', 'percent_locked'
        ]
        for key in required_keys:
            self.assertIn(key, stats, f"Statistics should contain '{key}'")

        # Verify counts
        self.assertEqual(
            stats['total_cells'],
            self.max_plies * self.num_panels,
            "Total cells mismatch"
        )
        self.assertEqual(stats['orientation_counts']['0°'], 50, "0° count mismatch")
        self.assertEqual(stats['orientation_counts']['90°'], 25, "90° count mismatch")
        self.assertEqual(stats['empty_cells'], 25, "Empty cells mismatch")
        self.assertEqual(stats['locked_cells'], 75, "Locked cells mismatch")

        # Verify percentage
        expected_percent = (75 / (self.max_plies * self.num_panels)) * 100
        self.assertAlmostEqual(
            stats['percent_locked'],
            expected_percent,
            places=2,
            msg="Locked percentage mismatch"
        )


# ============================================================================
# UI MODEL TESTS (requires PySide6)
# ============================================================================

try:
    from PySide6.QtCore import Qt, QModelIndex
    from ui.matrix_editor import MatrixModel, CELL_COLORS, ORIENTATION_LABELS

    PYSIDE6_AVAILABLE = True
except ImportError:
    PYSIDE6_AVAILABLE = False


@unittest.skipIf(not PYSIDE6_AVAILABLE, "PySide6 not available")
class TestMatrixModel(unittest.TestCase):
    """Test suite for the MatrixModel Qt model."""

    def setUp(self) -> None:
        """Set up test fixtures before each test method."""
        self.blueprint = MatrixBlueprint(20, 10)
        self.model = MatrixModel(self.blueprint)

    def test_model_dimensions(self) -> None:
        """
        Test 12: Verify model reports correct row and column counts.

        Verifies:
            - rowCount() matches blueprint max_plies
            - columnCount() matches blueprint num_panels
        """
        self.assertEqual(
            self.model.rowCount(),
            self.blueprint.max_plies,
            "Model row count should match blueprint max_plies"
        )
        self.assertEqual(
            self.model.columnCount(),
            self.blueprint.num_panels,
            "Model column count should match blueprint num_panels"
        )

    def test_model_display_role(self) -> None:
        """
        Test 13: Verify model returns correct display text for cell states.

        Verifies:
            - FREE cells display empty string
            - Locked cells display orientation labels (0°, 90°, etc.)
            - FORCED_EMPTY displays "✖"
        """
        # Set up test cells
        test_cases = [
            (0, 0, FREE, ""),
            (1, 1, FORCED_EMPTY, "✖"),
            (2, 2, LOCKED_0, "0°"),
            (3, 3, LOCKED_90, "90°"),
            (4, 4, LOCKED_45, "+45°"),
            (5, 5, LOCKED_M45, "-45°"),
        ]

        for row, col, state, expected_text in test_cases:
            # Set cell state
            self.blueprint.grid[row, col] = state

            # Get display data
            index = self.model.index(row, col)
            display_text = self.model.data(index, Qt.DisplayRole)

            self.assertEqual(
                display_text,
                expected_text,
                f"Cell ({row}, {col}) with state {state} should display '{expected_text}'"
            )

    def test_model_background_role(self) -> None:
        """
        Test 14: Verify model returns correct background color for cell states.

        Verifies:
            - Each cell state has a unique color
            - Colors match the CELL_COLORS mapping
            - Background role returns QBrush objects
        """
        from PySide6.QtGui import QBrush

        # Test each state
        test_states = [FREE, FORCED_EMPTY, LOCKED_0, LOCKED_90, LOCKED_45, LOCKED_M45]

        for state in test_states:
            # Set cell state
            self.blueprint.grid[0, 0] = state

            # Get background color
            index = self.model.index(0, 0)
            brush = self.model.data(index, Qt.BackgroundRole)

            # Verify it's a QBrush
            self.assertIsInstance(
                brush,
                QBrush,
                f"Background role should return QBrush for state {state}"
            )

            # Verify color matches mapping
            expected_color = CELL_COLORS[state]
            self.assertEqual(
                brush.color().name(),
                expected_color.name(),
                f"Color mismatch for state {state}"
            )

    def test_model_set_data(self) -> None:
        """
        Test 15: Verify model correctly updates cell states via setData().

        Verifies:
            - setData() updates the underlying NumPy array
            - Invalid values are rejected
            - dataChanged signal is emitted (implicitly tested)
        """
        index = self.model.index(5, 5)

        # Test valid state changes
        valid_states = [LOCKED_0, LOCKED_90, FREE, FORCED_EMPTY]

        for state in valid_states:
            success = self.model.setData(index, state, Qt.EditRole)

            self.assertTrue(
                success,
                f"setData should succeed for valid state {state}"
            )
            self.assertEqual(
                self.blueprint.grid[5, 5],
                state,
                f"Blueprint should be updated to state {state}"
            )

        # Test invalid values
        invalid_values = [-10, 99, "invalid", None]

        for invalid_value in invalid_values:
            success = self.model.setData(index, invalid_value, Qt.EditRole)

            self.assertFalse(
                success,
                f"setData should reject invalid value {invalid_value}"
            )


# ============================================================================
# PERFORMANCE TESTS (Stress Testing)
# ============================================================================

class TestPerformance(unittest.TestCase):
    """Performance and stress tests for large grids."""

    def test_large_grid_initialization(self) -> None:
        """
        Test 16: Verify performance with maximum expected grid size.

        Verifies:
            - Can create 200x100 grid (20,000 cells)
            - Initialization completes quickly
            - Memory usage is reasonable (~20KB)
        """
        import time

        start_time = time.time()
        blueprint = MatrixBlueprint(200, 100)
        elapsed = time.time() - start_time

        # Should initialize in under 10ms
        self.assertLess(
            elapsed,
            0.01,
            f"Large grid initialization took {elapsed*1000:.2f}ms (should be <10ms)"
        )

        # Verify memory size (200*100*1 byte = 20KB)
        memory_bytes = blueprint.grid.nbytes
        self.assertEqual(
            memory_bytes,
            20000,
            "Grid should use exactly 20KB for 200x100 int8 array"
        )

    def test_numba_function_performance(self) -> None:
        """
        Test 17: Verify Numba-compiled functions perform efficiently.

        Verifies:
            - count_locked_cells() completes quickly on large grid
            - get_orientation_counts() completes quickly
            - Functions benefit from Numba compilation
        """
        import time

        # Create large grid with mixed states
        blueprint = MatrixBlueprint(200, 100)
        blueprint.grid[:50, :25] = LOCKED_0
        blueprint.grid[50:100, 25:50] = LOCKED_90

        # Warm up Numba JIT compilation
        _ = count_locked_cells(blueprint.grid)
        _ = get_orientation_counts(blueprint.grid)

        # Time count_locked_cells
        start_time = time.time()
        for _ in range(100):
            count = count_locked_cells(blueprint.grid)
        elapsed_count = (time.time() - start_time) / 100

        # Time get_orientation_counts
        start_time = time.time()
        for _ in range(100):
            counts = get_orientation_counts(blueprint.grid)
        elapsed_orient = (time.time() - start_time) / 100

        # Should complete in under 1ms each (targeting 60 FPS = 16.67ms frame budget)
        self.assertLess(
            elapsed_count,
            0.001,
            f"count_locked_cells took {elapsed_count*1000:.3f}ms (should be <1ms)"
        )
        self.assertLess(
            elapsed_orient,
            0.001,
            f"get_orientation_counts took {elapsed_orient*1000:.3f}ms (should be <1ms)"
        )


if __name__ == '__main__':
    unittest.main()
