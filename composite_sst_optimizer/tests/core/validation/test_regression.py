"""Tests for regression and reproducibility."""
import pytest
import numpy as np
from src.core.validation.regression.deterministic import (
    DeterministicTester, RegressionTestSuite
)
from src.core.performance.numba_kernels import warm_up_jit
from src.core.performance.vectorized_ops import create_random_population


@pytest.fixture(scope="module", autouse=True)
def warmup():
    warm_up_jit()


class TestDeterministicReproducibility:
    """Test deterministic reproducibility."""
    
    def test_population_creation_reproducible(self):
        """Test that population creation is reproducible with same seed."""
        result = DeterministicTester.test_reproducibility(
            create_random_population,
            args=(100, 32, True, True),
            seed=42
        )
        
        assert result.is_reproducible, f"Population creation not reproducible: {result.difference}"
    
    def test_numpy_random_reproducible(self):
        """Test basic numpy random reproducibility."""
        def random_array():
            return np.random.randint(0, 4, size=(10, 8))
        
        result = DeterministicTester.test_reproducibility(
            random_array,
            seed=12345
        )
        
        assert result.is_reproducible


class TestRegressionSuite:
    """Test regression framework."""
    
    def test_golden_result_comparison(self):
        """Test comparison against golden results."""
        suite = RegressionTestSuite()
        
        # Register a golden result
        suite.register_golden("test_sum", 10.0)
        
        # Test function that should match
        def sum_func():
            return 10.0
        
        passed, msg = suite.run_regression("test_sum", sum_func)
        
        assert passed, msg
    
    def test_golden_result_failure(self):
        """Test that mismatches are detected."""
        suite = RegressionTestSuite()
        
        suite.register_golden("test_value", 100.0)
        
        def wrong_func():
            return 50.0
        
        passed, msg = suite.run_regression("test_value", wrong_func)
        
        assert not passed


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
