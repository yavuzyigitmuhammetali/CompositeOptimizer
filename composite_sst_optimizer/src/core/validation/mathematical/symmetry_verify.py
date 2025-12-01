"""
Mathematical verification of symmetry implementations.

Provides rigorous tests against analytical definitions.
"""
from typing import List, Tuple
import numpy as np


class SymmetryVerifier:
    """
    Mathematically verifies symmetry constraint implementations.
    
    Definition: A laminate is symmetric if θₖ = θ(n+1-k) for k=1 to n/2
    where n is the total number of plies.
    """
    
    @staticmethod
    def is_symmetric_mathematical(sequence: List[int]) -> bool:
        """
        Mathematical definition of symmetry.
        
        This is the GROUND TRUTH implementation.
        """
        n = len(sequence)
        half = n // 2
        
        for k in range(half):
            if sequence[k] != sequence[n - 1 - k]:
                return False
        
        return True
    
    @staticmethod
    def get_asymmetric_pairs(sequence: List[int]) -> List[Tuple[int, int, int, int]]:
        """
        Find all asymmetric ply pairs.
        
        Returns:
            List of (index1, angle1, index2, angle2) tuples
        """
        n = len(sequence)
        half = n // 2
        pairs = []
        
        for k in range(half):
            mirror_k = n - 1 - k
            if sequence[k] != sequence[mirror_k]:
                pairs.append((k, sequence[k], mirror_k, sequence[mirror_k]))
        
        return pairs
    
    @staticmethod
    def generate_test_cases() -> List[Tuple[List[int], bool, str]]:
        """
        Generate comprehensive test cases for symmetry.
        
        Returns:
            List of (sequence, expected_result, description)
        """
        return [
            # Basic cases
            ([45, -45, -45, 45], True, "Basic symmetric 4-ply"),
            ([0, 90, 90, 0], True, "Cross-ply symmetric"),
            ([45, 0, 90, 45], False, "Asymmetric 4-ply"),
            
            # Odd ply count
            ([45, 0, 90, 0, 45], True, "Symmetric 5-ply (center 90)"),
            ([45, 90, 0, 90, 45], True, "Symmetric 5-ply (center 0)"),
            ([45, 0, 90, 90, 45], False, "Asymmetric 5-ply"),
            
            # Longer sequences
            ([45, -45, 0, 90, 90, 0, -45, 45], True, "Symmetric 8-ply"),
            ([45, -45, 0, 90, 0, 90, -45, 45], False, "Asymmetric 8-ply"),
            
            # Edge cases
            ([45, 45], True, "Minimum even (2-ply)"),
            ([90], True, "Single ply (trivially symmetric)"),
            ([], True, "Empty (trivially symmetric)"),
            
            # All same angle
            ([0, 0, 0, 0], True, "All zeros (symmetric)"),
            ([45, 45, 45, 45], True, "All 45s (symmetric)"),
            
            # Complex
            ([45, -45, 0, 90, 45, -45, 90, 0, 0, 90, -45, 45, 90, 0, -45, 45], True, "16-ply symmetric"),
        ]
    
    @staticmethod
    def verify_implementation(check_func) -> Tuple[bool, List[str]]:
        """
        Verify a symmetry check implementation against ground truth.
        
        Args:
            check_func: Function that takes sequence and returns bool
            
        Returns:
            (all_passed, list of failure messages)
        """
        test_cases = SymmetryVerifier.generate_test_cases()
        failures = []
        
        for sequence, expected, description in test_cases:
            # Ground truth
            truth = SymmetryVerifier.is_symmetric_mathematical(sequence)
            
            # Sanity check: our expected should match ground truth
            assert truth == expected, f"Test case error: {description}"
            
            # Test implementation
            result = check_func(sequence)
            
            if result != expected:
                failures.append(
                    f"FAIL: {description} - Expected {expected}, got {result}"
                )
        
        return len(failures) == 0, failures


class BalanceVerifier:
    """
    Mathematically verifies balance constraint implementations.
    
    Definition: A laminate is balanced if count(+θ) = count(-θ) for all θ.
    """
    
    @staticmethod
    def is_balanced_mathematical(sequence: List[int]) -> bool:
        """
        Mathematical definition of balance.
        
        This is the GROUND TRUTH implementation.
        """
        from collections import Counter
        counts = Counter(sequence)
        
        # Check +45/-45 balance
        if counts.get(45, 0) != counts.get(-45, 0):
            return False
        
        # Note: 0 and 90 are self-balancing
        return True
    
    @staticmethod
    def get_imbalance(sequence: List[int]) -> int:
        """Get magnitude of imbalance."""
        from collections import Counter
        counts = Counter(sequence)
        return abs(counts.get(45, 0) - counts.get(-45, 0))
    
    @staticmethod
    def generate_test_cases() -> List[Tuple[List[int], bool, str]]:
        """Generate test cases for balance verification."""
        return [
            # Balanced cases
            ([45, -45, 0, 90], True, "Basic balanced"),
            ([45, 45, -45, -45], True, "Paired 45s"),
            ([0, 90, 0, 90], True, "No 45s (trivially balanced)"),
            ([45, -45, 45, -45], True, "All 45s balanced"),
            
            # Unbalanced cases
            ([45, 45, -45, 0], False, "More +45 than -45"),
            ([45, 0, 0, 0], False, "Single +45"),
            ([-45, -45, 0, 90], False, "Only -45s"),
            
            # Edge cases
            ([], True, "Empty (trivially balanced)"),
            ([0], True, "Single 0 (balanced)"),
            ([45], False, "Single +45 (unbalanced)"),
            
            # Complex
            ([45, -45, 45, -45, 0, 90, 90, 0, -45, 45, -45, 45], True, "Complex balanced"),
        ]
    
    @staticmethod
    def verify_implementation(check_func) -> Tuple[bool, List[str]]:
        """Verify a balance check implementation."""
        test_cases = BalanceVerifier.generate_test_cases()
        failures = []
        
        for sequence, expected, description in test_cases:
            truth = BalanceVerifier.is_balanced_mathematical(sequence)
            assert truth == expected, f"Test case error: {description}"
            
            result = check_func(sequence)
            
            if result != expected:
                failures.append(
                    f"FAIL: {description} - Expected {expected}, got {result}"
                )
        
        return len(failures) == 0, failures


class ContiguityVerifier:
    """
    Mathematically verifies contiguity constraint implementations.
    
    Definition: No more than N consecutive plies of the same angle.
    """
    
    @staticmethod
    def get_max_run_length(sequence: List[int]) -> int:
        """Get maximum consecutive run of same angle."""
        if not sequence:
            return 0
        
        max_run = 1
        current_run = 1
        
        for i in range(1, len(sequence)):
            if sequence[i] == sequence[i-1]:
                current_run += 1
                max_run = max(max_run, current_run)
            else:
                current_run = 1
        
        return max_run
    
    @staticmethod
    def is_contiguous_mathematical(sequence: List[int], max_consecutive: int = 4) -> bool:
        """Mathematical definition of contiguity constraint."""
        return ContiguityVerifier.get_max_run_length(sequence) <= max_consecutive
    
    @staticmethod
    def generate_test_cases(max_consecutive: int = 4) -> List[Tuple[List[int], bool, str]]:
        """Generate test cases for contiguity verification."""
        return [
            # Passing cases
            ([0, 0, 0, 0, 45, 45], True, "4 consecutive (at limit)"),
            ([0, 0, 0, 45, 0, 0, 0, 45], True, "Multiple short runs"),
            ([0, 45, -45, 90], True, "All different"),
            
            # Failing cases
            ([0, 0, 0, 0, 0], False, "5 consecutive zeros"),
            ([45, 45, 45, 45, 45, 45], False, "6 consecutive 45s"),
            ([0, 0, 0, 0, 0, 0, 0, 0], False, "8 consecutive"),
            
            # Edge cases
            ([], True, "Empty"),
            ([0], True, "Single ply"),
            ([0, 0], True, "Two same"),
        ]


class DisorientationVerifier:
    """
    Mathematically verifies disorientation constraint implementations.
    
    Definition: |θᵢ - θᵢ₊₁| ≤ max_diff for all adjacent pairs.
    Note: Must handle angle wrapping (e.g., 45 to -45 is 90°, not valid).
    """
    
    VALID_ANGLES = [0, 45, -45, 90]
    
    # Pre-computed angle differences
    ANGLE_DIFF = {
        (0, 0): 0,
        (0, 45): 45,
        (0, -45): 45,
        (0, 90): 90,
        (45, 0): 45,
        (45, 45): 0,
        (45, -45): 90,  # This is the critical one!
        (45, 90): 45,
        (-45, 0): 45,
        (-45, 45): 90,
        (-45, -45): 0,
        (-45, 90): 45,
        (90, 0): 90,
        (90, 45): 45,
        (90, -45): 45,
        (90, 90): 0,
    }
    
    @staticmethod
    def get_angle_difference(angle1: int, angle2: int) -> int:
        """Get minimum angle difference between two angles."""
        return DisorientationVerifier.ANGLE_DIFF.get((angle1, angle2), 180)
    
    @staticmethod
    def is_valid_disorientation_mathematical(
        sequence: List[int],
        max_diff: int = 45
    ) -> bool:
        """Mathematical definition of disorientation constraint."""
        for i in range(len(sequence) - 1):
            diff = DisorientationVerifier.get_angle_difference(
                sequence[i], sequence[i+1]
            )
            if diff > max_diff:
                return False
        return True
    
    @staticmethod
    def get_violations(sequence: List[int], max_diff: int = 45) -> List[Tuple[int, int, int, int]]:
        """
        Get all disorientation violations.
        
        Returns:
            List of (index, angle1, angle2, actual_diff)
        """
        violations = []
        
        for i in range(len(sequence) - 1):
            diff = DisorientationVerifier.get_angle_difference(
                sequence[i], sequence[i+1]
            )
            if diff > max_diff:
                violations.append((i, sequence[i], sequence[i+1], diff))
        
        return violations
    
    @staticmethod
    def generate_test_cases(max_diff: int = 45) -> List[Tuple[List[int], bool, str]]:
        """Generate test cases for disorientation verification."""
        return [
            # Valid transitions
            ([0, 45, 90, 45, 0], True, "Valid: 0→45→90→45→0"),
            ([45, 0, -45, 0, 45], True, "Valid: alternating through 0"),
            ([0, 45, 0, 45], True, "Valid: 0↔45"),
            
            # Invalid transitions
            ([0, 90, 0], False, "Invalid: 0→90 (90° diff)"),
            ([45, -45, 45], False, "Invalid: 45→-45 (90° diff)"),
            ([0, 90, 45, -45], False, "Invalid: multiple violations"),
            
            # Edge cases
            ([], True, "Empty"),
            ([0], True, "Single ply"),
            ([0, 0, 0], True, "All same (0° diff)"),
        ]
