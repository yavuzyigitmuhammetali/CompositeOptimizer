"""Tests for Numba JIT kernels - correctness verification."""
import pytest
import numpy as np
from src.core.performance.numba_kernels import (
    check_symmetry_single,
    check_symmetry_population,
    check_balance_single,
    check_balance_population,
    check_contiguity_single,
    check_contiguity_population,
    check_disorientation_single,
    check_disorientation_population,
    check_ten_percent_rule,
    compute_all_constraints_population,
    compute_penalties_population,
    encode_angles,
    decode_angles,
    warm_up_jit
)


@pytest.fixture(scope="module", autouse=True)
def warmup():
    """Warm up JIT before tests."""
    warm_up_jit()


class TestSymmetry:
    def test_symmetric_laminate(self):
        # [0, 45, -45, 90, 90, -45, 45, 0] in encoded form
        laminate = np.array([0, 1, 2, 3, 3, 2, 1, 0], dtype=np.int8)
        assert check_symmetry_single(laminate) == True
    
    def test_asymmetric_laminate(self):
        laminate = np.array([0, 1, 2, 3, 0, 2, 1, 0], dtype=np.int8)
        assert check_symmetry_single(laminate) == False
    
    def test_odd_ply_symmetric(self):
        # [45, 0, 90, 0, 45] - symmetric with center 90
        laminate = np.array([1, 0, 3, 0, 1], dtype=np.int8)
        assert check_symmetry_single(laminate) == True
    
    def test_population_symmetry(self):
        population = np.array([
            [0, 1, 2, 3, 3, 2, 1, 0],  # Symmetric
            [0, 1, 2, 3, 0, 2, 1, 0],  # Not symmetric
            [1, 1, 2, 2, 2, 2, 1, 1],  # Symmetric
        ], dtype=np.int8)
        
        results = check_symmetry_population(population)
        
        assert results[0] == True
        assert results[1] == False
        assert results[2] == True


class TestBalance:
    def test_balanced_laminate(self):
        # Equal +45 (1) and -45 (2)
        laminate = np.array([0, 1, 2, 3, 3, 2, 1, 0], dtype=np.int8)
        assert check_balance_single(laminate) == True
    
    def test_unbalanced_laminate(self):
        # More +45 than -45
        laminate = np.array([1, 1, 1, 2, 0, 0, 3, 3], dtype=np.int8)
        assert check_balance_single(laminate) == False
    
    def test_no_45_is_balanced(self):
        # Only 0 and 90 - trivially balanced
        laminate = np.array([0, 3, 3, 0, 0, 3, 3, 0], dtype=np.int8)
        assert check_balance_single(laminate) == True


class TestContiguity:
    def test_within_limit(self):
        # Max 3 consecutive same angle
        laminate = np.array([0, 0, 0, 1, 1, 1, 2, 2], dtype=np.int8)
        assert check_contiguity_single(laminate, max_consecutive=4) == True
    
    def test_exceeds_limit(self):
        # 5 consecutive zeros
        laminate = np.array([0, 0, 0, 0, 0, 1, 2, 3], dtype=np.int8)
        assert check_contiguity_single(laminate, max_consecutive=4) == False
    
    def test_exactly_at_limit(self):
        laminate = np.array([0, 0, 0, 0, 1, 1, 1, 1], dtype=np.int8)
        assert check_contiguity_single(laminate, max_consecutive=4) == True
    
    def test_early_exit_performance(self):
        # Violation at position 4 - should exit early
        laminate = np.array([0, 0, 0, 0, 0, 1, 2, 3, 1, 2, 3, 1, 2, 3], dtype=np.int8)
        assert check_contiguity_single(laminate, max_consecutive=4) == False


class TestDisorientation:
    def test_valid_transitions(self):
        # All adjacent differ by ≤45°
        laminate = np.array([0, 1, 3, 2, 0], dtype=np.int8)  # 0→45→90→-45→0
        assert check_disorientation_single(laminate, max_angle_diff=45) == True
    
    def test_invalid_transition(self):
        # 0→90 is 90° difference
        laminate = np.array([0, 3, 0, 3], dtype=np.int8)  # 0→90→0→90
        assert check_disorientation_single(laminate, max_angle_diff=45) == False
    
    def test_45_to_minus45(self):
        # 45→-45 is 90° difference
        laminate = np.array([0, 1, 2, 0], dtype=np.int8)  # 0→45→-45→0
        assert check_disorientation_single(laminate, max_angle_diff=45) == False


class TestTenPercentRule:
    def test_passes_with_equal_distribution(self):
        # 2 of each in 8 plies = 25% each
        laminate = np.array([0, 1, 2, 3, 0, 1, 2, 3], dtype=np.int8)
        assert check_ten_percent_rule(laminate, min_fraction=0.1) == True
    
    def test_fails_with_missing_angle(self):
        # No 90° plies
        laminate = np.array([0, 1, 2, 0, 1, 2, 0, 1], dtype=np.int8)
        assert check_ten_percent_rule(laminate, min_fraction=0.1) == False
    
    def test_boundary_case(self):
        # 10 plies, need at least 1 of each (10%)
        laminate = np.array([0, 1, 2, 3, 0, 0, 0, 0, 0, 0], dtype=np.int8)
        assert check_ten_percent_rule(laminate, min_fraction=0.1) == True


class TestCombinedConstraints:
    def test_all_constraints_feasible(self):
        # Symmetric, balanced, valid contiguity/disorientation
        population = np.array([
            [1, 0, 2, 3, 3, 2, 0, 1],  # Valid
        ], dtype=np.int8)
        
        (feasible, sym, bal, cont, dis, ten, cov) = compute_all_constraints_population(
            population, max_contiguous=4, max_disorientation=45
        )
        
        assert feasible[0] == True
        assert sym[0] == True
        assert bal[0] == True
    
    def test_penalty_calculation(self):
        # Some violations
        population = np.array([
            [0, 0, 0, 0, 0, 0, 0, 0],  # Many violations
            [1, 0, 2, 3, 3, 2, 0, 1],  # Valid
        ], dtype=np.int8)
        
        penalties = compute_penalties_population(population)
        
        # First should have high penalty, second should be low/zero
        assert penalties[0] > penalties[1]


class TestEncoding:
    def test_encode_decode_roundtrip(self):
        original = np.array([0, 45, -45, 90, 0, 45], dtype=np.int16)
        encoded = encode_angles(original)
        decoded = decode_angles(encoded)
        
        np.testing.assert_array_equal(original, decoded)
    
    def test_encoding_values(self):
        angles = np.array([0, 45, -45, 90], dtype=np.int16)
        encoded = encode_angles(angles)
        
        assert encoded[0] == 0  # 0°
        assert encoded[1] == 1  # 45°
        assert encoded[2] == 2  # -45°
        assert encoded[3] == 3  # 90°


class TestPerformanceRegression:
    """Ensure Numba functions are actually faster than Python."""
    
    def test_population_faster_than_loop(self):
        import time
        
        population = np.random.randint(0, 4, size=(50000, 32), dtype=np.int8)
        
        # Numba version
        start = time.perf_counter()
        for _ in range(10):
            check_symmetry_population(population)
        numba_time = time.perf_counter() - start
        
        # Pure Python version
        def python_symmetry(pop):
            results = []
            for ind in pop:
                n = len(ind)
                is_sym = all(ind[i] == ind[n-1-i] for i in range(n//2))
                results.append(is_sym)
            return results
        
        start = time.perf_counter()
        python_symmetry(population)  # Just once
        python_time = time.perf_counter() - start
        
        # Numba should be at least 5x faster (typically 50-100x)
        assert numba_time < python_time, f"Numba ({numba_time}s) not faster than Python ({python_time}s)"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
