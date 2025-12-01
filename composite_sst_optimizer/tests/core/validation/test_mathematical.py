"""Tests for mathematical verification."""
import pytest
import numpy as np
from src.core.validation.mathematical.symmetry_verify import (
    SymmetryVerifier, BalanceVerifier, ContiguityVerifier, DisorientationVerifier
)
from src.core.performance.numba_kernels import (
    check_symmetry_single, check_balance_single,
    check_contiguity_single, check_disorientation_single,
    encode_angles, warm_up_jit
)


@pytest.fixture(scope="module", autouse=True)
def warmup():
    warm_up_jit()


class TestSymmetryVerification:
    """Verify symmetry implementation against mathematical definition."""
    
    def test_all_symmetry_cases(self):
        """Test symmetry implementation against all ground truth cases."""
        test_cases = SymmetryVerifier.generate_test_cases()
        
        for sequence, expected, description in test_cases:
            # Encode for Numba
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            
            # Test Numba implementation
            result = check_symmetry_single(encoded)
            
            assert result == expected, f"FAIL: {description}"
    
    def test_implementation_verification(self):
        """Full verification suite."""
        def check_wrapper(seq):
            encoded = encode_angles(np.array(seq, dtype=np.int16))
            return check_symmetry_single(encoded)
        
        passed, failures = SymmetryVerifier.verify_implementation(check_wrapper)
        
        assert passed, f"Symmetry verification failed:\n" + "\n".join(failures)


class TestBalanceVerification:
    """Verify balance implementation against mathematical definition."""
    
    def test_all_balance_cases(self):
        """Test balance implementation against all ground truth cases."""
        test_cases = BalanceVerifier.generate_test_cases()
        
        for sequence, expected, description in test_cases:
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            result = check_balance_single(encoded)
            
            assert result == expected, f"FAIL: {description}"
    
    def test_implementation_verification(self):
        """Full verification suite."""
        def check_wrapper(seq):
            encoded = encode_angles(np.array(seq, dtype=np.int16))
            return check_balance_single(encoded)
        
        passed, failures = BalanceVerifier.verify_implementation(check_wrapper)
        
        assert passed, f"Balance verification failed:\n" + "\n".join(failures)


class TestContiguityVerification:
    """Verify contiguity implementation."""
    
    def test_all_contiguity_cases(self):
        """Test contiguity against ground truth."""
        test_cases = ContiguityVerifier.generate_test_cases(max_consecutive=4)
        
        for sequence, expected, description in test_cases:
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            result = check_contiguity_single(encoded, 4)
            
            assert result == expected, f"FAIL: {description}"
    
    def test_max_run_length_calculation(self):
        """Test run length calculation."""
        cases = [
            ([0, 0, 0, 0, 45], 4),
            ([0, 0, 0, 0, 0], 5),
            ([0, 45, 0, 45], 1),
            ([45, 45, 45], 3),
        ]
        
        for sequence, expected_max in cases:
            actual = ContiguityVerifier.get_max_run_length(sequence)
            assert actual == expected_max


class TestDisorientationVerification:
    """Verify disorientation implementation."""
    
    def test_all_disorientation_cases(self):
        """Test disorientation against ground truth."""
        test_cases = DisorientationVerifier.generate_test_cases(max_diff=45)
        
        for sequence, expected, description in test_cases:
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            result = check_disorientation_single(encoded, 45)
            
            assert result == expected, f"FAIL: {description}"
    
    def test_angle_difference_lookup(self):
        """Test angle difference calculations."""
        # Critical case: 45 to -45 should be 90°
        diff = DisorientationVerifier.get_angle_difference(45, -45)
        assert diff == 90, f"45 to -45 should be 90°, got {diff}"
        
        # 0 to 90 should be 90°
        diff = DisorientationVerifier.get_angle_difference(0, 90)
        assert diff == 90
        
        # 0 to 45 should be 45°
        diff = DisorientationVerifier.get_angle_difference(0, 45)
        assert diff == 45


class TestCLTCalculations:
    """Test Classical Lamination Theory calculations."""
    
    def test_abd_symmetry_verification(self):
        """Verify B=0 for symmetric laminate."""
        from src.core.validation.benchmarks.le_riche_haftka import AnalyticalCLT
        from src.core.validation.benchmarks.materials import IM7_8552
        
        # Symmetric laminate
        symmetric_seq = [45, -45, 0, 90, 90, 0, -45, 45]
        
        A, B, D = AnalyticalCLT.compute_ABD_matrices(symmetric_seq, IM7_8552)
        
        # B should be zero for symmetric laminate
        assert AnalyticalCLT.verify_symmetry_from_B(B), "B matrix should be zero for symmetric laminate"
    
    def test_abd_balance_verification(self):
        """Verify A16=A26=0 for balanced laminate."""
        from src.core.validation.benchmarks.le_riche_haftka import AnalyticalCLT
        from src.core.validation.benchmarks.materials import IM7_8552
        
        # Balanced laminate
        balanced_seq = [45, -45, 0, 90, 90, 0, -45, 45]
        
        A, B, D = AnalyticalCLT.compute_ABD_matrices(balanced_seq, IM7_8552)
        
        # A16 and A26 should be zero for balanced laminate
        assert AnalyticalCLT.verify_balance_from_A(A), "A16/A26 should be zero for balanced laminate"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
