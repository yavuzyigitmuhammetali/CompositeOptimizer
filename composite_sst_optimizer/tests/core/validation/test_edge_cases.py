"""Tests for edge cases."""
import pytest
import numpy as np
from src.core.validation.edge_cases.ply_count_cases import (
    PlyCountEdgeCases, ConstraintBoundaryCases
)
from src.core.performance.numba_kernels import (
    check_symmetry_single, check_balance_single,
    check_ten_percent_rule, check_contiguity_single,
    encode_angles, warm_up_jit
)


@pytest.fixture(scope="module", autouse=True)
def warmup():
    warm_up_jit()


class TestOddEvenPlyCounts:
    """Test odd and even ply count handling."""
    
    def test_odd_ply_symmetry(self):
        """Verify symmetry works for odd ply counts."""
        odd_cases = PlyCountEdgeCases.get_odd_ply_cases()
        
        for sequence, expected in odd_cases:
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            result = check_symmetry_single(encoded)
            
            assert result == expected["symmetric"], (
                f"Odd ply case failed: {expected['description']}"
            )
    
    def test_even_ply_symmetry(self):
        """Verify symmetry works for even ply counts."""
        even_cases = PlyCountEdgeCases.get_even_ply_cases()
        
        for sequence, expected in even_cases:
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            result = check_symmetry_single(encoded)
            
            assert result == expected["symmetric"], (
                f"Even ply case failed: {expected['description']}"
            )


class TestTenPercentBoundary:
    """Test 10% rule at boundary conditions."""
    
    def test_boundary_cases(self):
        """Test 10% rule at exact boundaries."""
        cases = PlyCountEdgeCases.get_boundary_10_percent_cases()
        
        for sequence, should_pass, description in cases:
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            result = check_ten_percent_rule(encoded, 0.1)
            
            assert result == should_pass, f"10% boundary case failed: {description}"


class TestContiguityBoundary:
    """Test contiguity at boundary conditions."""
    
    def test_boundary_cases(self):
        """Test contiguity at exact limits."""
        cases = ConstraintBoundaryCases.get_contiguity_boundary_cases(max_consecutive=4)
        
        for sequence, should_pass, description in cases:
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            result = check_contiguity_single(encoded, 4)
            
            assert result == should_pass, f"Contiguity boundary case failed: {description}"


class TestMinimumLaminates:
    """Test minimum valid laminate configurations."""
    
    def test_minimum_valid(self):
        """Test minimum valid laminates."""
        min_cases = PlyCountEdgeCases.get_minimum_valid_laminates()
        
        for sequence, description in min_cases:
            encoded = encode_angles(np.array(sequence, dtype=np.int16))
            
            # Should at least not crash
            _ = check_symmetry_single(encoded)
            _ = check_balance_single(encoded)
    
    def test_4_ply_constraints(self):
        """Test that 4-ply can satisfy basic constraints."""
        # [±45]s
        sequence = [45, -45, -45, 45]
        encoded = encode_angles(np.array(sequence, dtype=np.int16))
        
        assert check_symmetry_single(encoded) == True
        assert check_balance_single(encoded) == True


class TestExtremePlyCounts:
    """Test with extreme ply counts."""
    
    def test_large_ply_count(self):
        """Test handling of large ply counts."""
        # 100-ply symmetric balanced laminate
        half = [45, -45, 0, 90] * 12 + [0, 0]  # 50 plies
        sequence = half + half[::-1]
        
        encoded = encode_angles(np.array(sequence, dtype=np.int16))
        
        # Should complete without error
        sym_result = check_symmetry_single(encoded)
        bal_result = check_balance_single(encoded)
        
        assert sym_result == True
        assert bal_result == True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
