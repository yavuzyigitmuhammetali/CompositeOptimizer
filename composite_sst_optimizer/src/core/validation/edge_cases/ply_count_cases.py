"""
Edge case testing for ply count variations.

Tests behavior at boundaries and unusual configurations.
"""
from typing import List, Dict, Tuple, Callable
from dataclasses import dataclass
import numpy as np


@dataclass
class EdgeCaseResult:
    """Result of edge case test."""
    case_name: str
    passed: bool
    expected: str
    actual: str
    details: Dict = None


class PlyCountEdgeCases:
    """
    Test cases for ply count edge conditions.
    """
    
    @staticmethod
    def get_minimum_valid_laminates() -> List[Tuple[List[int], str]]:
        """
        Get minimum valid laminate configurations.
        
        Returns:
            List of (sequence, description)
        """
        return [
            # 4-ply minimum for symmetric + balanced
            ([45, -45, -45, 45], "4-ply [±45]s"),
            ([0, 90, 90, 0], "4-ply [0/90]s"),
            
            # Cannot satisfy all rules with fewer
            # 2-ply can be symmetric but not balanced with ±45
            ([0, 0], "2-ply [0]s (minimal symmetric)"),
        ]
    
    @staticmethod
    def get_odd_ply_cases() -> List[Tuple[List[int], Dict]]:
        """
        Get odd ply count test cases.
        
        Returns:
            List of (sequence, expected_properties)
        """
        return [
            # 5-ply symmetric
            ([45, 0, 90, 0, 45], {
                "symmetric": True,
                "balanced": False,  # Odd +45 count
                "description": "5-ply with center 90"
            }),
            
            # 7-ply
            ([45, -45, 0, 90, 0, -45, 45], {
                "symmetric": True,
                "balanced": True,
                "description": "7-ply symmetric balanced"
            }),
            
            # 9-ply
            ([45, -45, 0, 90, 0, 90, 0, -45, 45], {
                "symmetric": True,
                "balanced": True,
                "description": "9-ply"
            }),
        ]
    
    @staticmethod
    def get_even_ply_cases() -> List[Tuple[List[int], Dict]]:
        """Get even ply count test cases."""
        return [
            # 4-ply
            ([45, -45, -45, 45], {
                "symmetric": True,
                "balanced": True,
                "description": "4-ply [±45]s"
            }),
            
            # 8-ply
            ([45, -45, 0, 90, 90, 0, -45, 45], {
                "symmetric": True,
                "balanced": True,
                "description": "8-ply"
            }),
            
            # 16-ply (common in industry)
            ([45, -45, 0, 90, 0, 45, -45, 90, 
              90, -45, 45, 0, 90, 0, -45, 45], {
                "symmetric": True,
                "balanced": True,
                "description": "16-ply industry standard"
            }),
        ]
    
    @staticmethod
    def get_boundary_10_percent_cases() -> List[Tuple[List[int], bool, str]]:
        """
        Get cases testing 10% rule boundary.
        
        Returns:
            List of (sequence, should_pass, description)
        """
        return [
            # 10-ply: need 1 of each (10%)
            ([0, 45, 0, 90, 0, 0, 0, 0, 90, 0], False, "10-ply: 0-45%, missing -45"),
            ([0, 45, -45, 90, 0, 0, 90, 0, -45, 45], True, "10-ply: exactly 10% each"),
            
            # 20-ply: need 2 of each (10%)
            ([0]*8 + [90]*8 + [45, -45, 45, -45], True, "20-ply: boundary (2 of ±45)"),
            ([0]*10 + [90]*8 + [45, -45], False, "20-ply: only 1 each ±45"),
            
            # 8-ply: need at least 1 of each (rounds up from 0.8)
            ([0, 0, 45, -45, -45, 45, 90, 0], True, "8-ply: 1+ of each"),
            ([0, 0, 0, 0, 45, -45, 0, 0], False, "8-ply: missing angle coverage"),
        ]
    
    @staticmethod
    def get_extreme_ply_counts() -> List[Tuple[int, str, Dict]]:
        """
        Get extreme ply count configurations for stress testing.
        
        Returns:
            List of (ply_count, description, constraints)
        """
        return [
            (4, "Minimum practical", {"symmetric": True, "balanced": True}),
            (8, "Thin panel", {"symmetric": True, "balanced": True}),
            (16, "Light structure", {"symmetric": True, "balanced": True}),
            (32, "Standard aerospace", {"symmetric": True, "balanced": True}),
            (48, "Le Riche benchmark", {"symmetric": True, "balanced": True}),
            (64, "Thick structure", {"symmetric": True, "balanced": True}),
            (100, "Heavy structure", {"symmetric": True, "balanced": True}),
            (200, "Extreme stress test", {"symmetric": True, "balanced": True}),
        ]


class ConstraintBoundaryCases:
    """
    Test cases for constraint boundary conditions.
    """
    
    @staticmethod
    def get_contiguity_boundary_cases(max_consecutive: int = 4) -> List[Tuple[List[int], bool, str]]:
        """Cases at contiguity constraint boundary."""
        n = max_consecutive
        return [
            # At limit
            ([0] * n + [45], True, f"Exactly {n} consecutive (pass)"),
            
            # Over limit
            ([0] * (n + 1) + [45], False, f"{n+1} consecutive (fail)"),
            
            # Multiple runs at limit
            ([0] * n + [45] * n + [0] * n, True, f"Multiple runs at limit"),
            
            # One over in middle
            ([45] * 2 + [0] * (n + 1) + [45] * 2, False, f"Violation in middle"),
        ]
    
    @staticmethod
    def get_fully_constrained_cases() -> List[Tuple[Dict, str]]:
        """
        Cases with all positions locked.
        
        Returns:
            List of (lock_config, description)
        """
        return [
            # All locked - valid
            ({"locked": {0: 45, 1: -45, 2: 0, 3: 90, 4: 90, 5: 0, 6: -45, 7: 45}},
             "8-ply fully locked valid"),
            
            # All locked - invalid
            ({"locked": {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0}},
             "8-ply fully locked all zeros (invalid)"),
        ]


def run_edge_case_tests(
    check_symmetry: Callable,
    check_balance: Callable,
    check_contiguity: Callable,
    check_ten_percent: Callable
) -> List[EdgeCaseResult]:
    """
    Run all edge case tests.
    
    Args:
        check_*: Constraint checking functions
        
    Returns:
        List of EdgeCaseResult
    """
    results = []
    
    # Odd ply tests
    for sequence, expected in PlyCountEdgeCases.get_odd_ply_cases():
        result = EdgeCaseResult(
            case_name=expected["description"],
            passed=check_symmetry(sequence) == expected["symmetric"],
            expected=str(expected["symmetric"]),
            actual=str(check_symmetry(sequence))
        )
        results.append(result)
    
    # 10% boundary tests
    for sequence, should_pass, desc in PlyCountEdgeCases.get_boundary_10_percent_cases():
        result = EdgeCaseResult(
            case_name=desc,
            passed=check_ten_percent(sequence) == should_pass,
            expected=str(should_pass),
            actual=str(check_ten_percent(sequence))
        )
        results.append(result)
    
    return results
