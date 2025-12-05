"""
═══════════════════════════════════════════════════════════════════════════════
                    SST VALIDATOR - External Rigorous Validator
                              v1.1.0 - Symmetric-Aware Inspector
═══════════════════════════════════════════════════════════════════════════════

PURPOSE:
This module provides a RIGOROUS external validator for the CompositeOptimizer.
It verifies that solutions satisfy all required constraints using exact
algorithms specified in the validation requirements.

VALIDATION ALGORITHMS:
1. CHECK_USER_LOCKS      - Verify locked cells match solver output
2. CHECK_USER_TARGETS    - Verify angle target counts per panel
3. CHECK_PHYSICS_IDENTITY - Verify ply angle identity across panels
4. CHECK_SYMMETRY_ROBUST  - Verify symmetry using active laminate (not grid rows)
5. CHECK_BALANCE         - Verify +45/-45 balance per panel
6. CHECK_DISTRIBUTED_SPACING - Verify 1-in-4 rule for DISTRIBUTED strategy
                             (v1.1: Allows symmetric pair drops near center)

v1.1.0 UPDATE:
- CHECK_DISTRIBUTED_SPACING now allows symmetric pair drops (where j = max_plies-1-i)
- When symmetry is enforced, drops at position i and mirror must occur together
- Near the center, mirror positions are adjacent - this is physically necessary

Author: CompositeOptimizer QA Team
Version: 1.1.0 - Symmetric-Aware Inspector
═══════════════════════════════════════════════════════════════════════════════
"""

from typing import Dict, List, Tuple, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


# =============================================================================
# CONSTANTS (mirrored from composite_optimizer for independence)
# =============================================================================

class Angle:
    """Ply angle encoding for validation."""
    DROP = -1
    DEG_0 = 0
    DEG_45 = 1
    DEG_M45 = 2
    DEG_90 = 3


ANGLE_DISPLAY: Dict[int, str] = {
    -1: 'DROP',
    0: '0',
    1: '+45',
    2: '-45',
    3: '90'
}


# =============================================================================
# VALIDATION RESULT DATA STRUCTURES
# =============================================================================

@dataclass
class ValidationFailure:
    """Represents a single validation failure."""
    check_name: str
    message: str
    severity: str = "ERROR"  # ERROR, WARNING
    
    def __str__(self) -> str:
        return f"[{self.severity}] {self.check_name}: {self.message}"


@dataclass
class ValidationResult:
    """Results from a single validation check."""
    check_name: str
    passed: bool
    failures: List[ValidationFailure] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)
    
    def __str__(self) -> str:
        status = "✅ PASSED" if self.passed else "❌ FAILED"
        return f"{self.check_name}: {status} ({len(self.failures)} issues)"


@dataclass
class ValidationReport:
    """Complete validation report for an optimizer solution."""
    optimizer_name: str
    strategy: str
    total_checks: int
    passed_checks: int
    failed_checks: int
    results: Dict[str, ValidationResult] = field(default_factory=dict)
    all_failures: List[ValidationFailure] = field(default_factory=list)
    
    @property
    def all_passed(self) -> bool:
        return self.failed_checks == 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary format."""
        return {
            'optimizer_name': self.optimizer_name,
            'strategy': self.strategy,
            'total_checks': self.total_checks,
            'passed_checks': self.passed_checks,
            'failed_checks': self.failed_checks,
            'all_passed': self.all_passed,
            'results': {k: {'passed': v.passed, 'failure_count': len(v.failures)} 
                       for k, v in self.results.items()},
            'all_failures': [str(f) for f in self.all_failures]
        }


# =============================================================================
# SST VALIDATOR CLASS
# =============================================================================

class SSTValidator:
    """
    Rigorous External Validator for CompositeOptimizer Solutions.
    
    This validator performs independent verification of optimizer solutions
    using exact algorithms to ensure correctness of:
    - User constraints (locks, targets)
    - Physical constraints (identity, continuity)
    - Engineering rules (symmetry, balance)
    - Strategy-specific rules (distributed spacing)
    
    Usage:
        >>> from sst_validator import SSTValidator
        >>> validator = SSTValidator()
        >>> report = validator.validate(optimizer)
        >>> if not report.all_passed:
        ...     for failure in report.all_failures:
        ...         print(failure)
    """
    
    def __init__(self, verbose: bool = True):
        """
        Initialize the validator.
        
        Args:
            verbose: If True, print validation report to stdout
        """
        self.verbose = verbose
    
    def validate(self, optimizer) -> ValidationReport:
        """
        Perform complete validation of an optimizer solution.
        
        Args:
            optimizer: CompositeOptimizer instance with a solved solution
        
        Returns:
            ValidationReport containing all check results
        """
        # Initialize report
        strategy_name = optimizer.strategy.name if hasattr(optimizer, 'strategy') else "UNKNOWN"
        report = ValidationReport(
            optimizer_name="CompositeOptimizer",
            strategy=strategy_name,
            total_checks=0,
            passed_checks=0,
            failed_checks=0
        )
        
        if optimizer.solution_matrix is None:
            if self.verbose:
                print("\n❌ VALIDATION ABORTED: No solution available")
            return report
        
        # Run all validation checks
        checks = [
            ("CHECK_USER_LOCKS", self._check_user_locks),
            ("CHECK_USER_TARGETS", self._check_user_targets),
            ("CHECK_PHYSICS_IDENTITY", self._check_physics_identity),
            ("CHECK_SYMMETRY_ROBUST", self._check_symmetry_robust),
            ("CHECK_BALANCE", self._check_balance),
            ("CHECK_DISTRIBUTED_SPACING", self._check_distributed_spacing),
        ]
        
        for check_name, check_func in checks:
            result = check_func(optimizer)
            report.results[check_name] = result
            report.total_checks += 1
            
            if result.passed:
                report.passed_checks += 1
            else:
                report.failed_checks += 1
                report.all_failures.extend(result.failures)
        
        # Print report if verbose
        if self.verbose:
            self._print_report(report)
        
        return report
    
    # =========================================================================
    # ALGORITHM 1: CHECK_USER_LOCKS
    # =========================================================================
    
    def _check_user_locks(self, optimizer) -> ValidationResult:
        """
        ALGORITHM 1: CHECK_USER_LOCKS(optimizer)
        
        1. Loop through optimizer.locked_cells (Format: {(panel, row): angle})
        2. Get actual value from solver: val = optimizer.X[panel, row]
        3. If val != lock_value, Record FAILURE
        
        Note: The optimizer stores locks in self.locks as LockConstraint objects.
        We need to get the solution value from solution_matrix.
        """
        result = ValidationResult(check_name="CHECK_USER_LOCKS", passed=True)
        
        # Get locked cells - optimizer stores them as LockConstraint objects
        if not hasattr(optimizer, 'locks') or not optimizer.locks:
            result.details['info'] = "No user locks defined"
            return result
        
        lock_count = 0
        for lock in optimizer.locks:
            panel = lock.panel
            row = lock.ply_index
            expected_angle = lock.angle
            
            # Get actual value from solution matrix
            if panel >= optimizer.n_panels or row >= optimizer.max_plies:
                result.failures.append(ValidationFailure(
                    check_name="CHECK_USER_LOCKS",
                    message=f"Lock out of bounds at P{panel}R{row}"
                ))
                result.passed = False
                continue
            
            actual_value = optimizer.solution_matrix[panel, row]
            
            if actual_value != expected_angle:
                result.failures.append(ValidationFailure(
                    check_name="CHECK_USER_LOCKS",
                    message=f"Lock Mismatch at P{panel}R{row}. Expected {ANGLE_DISPLAY.get(expected_angle, expected_angle)}, Got {ANGLE_DISPLAY.get(actual_value, actual_value)}"
                ))
                result.passed = False
            
            lock_count += 1
        
        result.details['locks_checked'] = lock_count
        return result
    
    # =========================================================================
    # ALGORITHM 2: CHECK_USER_TARGETS
    # =========================================================================
    
    def _check_user_targets(self, optimizer) -> ValidationResult:
        """
        ALGORITHM 2: CHECK_USER_TARGETS(optimizer)
        
        1. Loop through optimizer.target_counts (Format: panel_idx -> {angle: count})
        2. For that panel, Count occurrences of angle in the solution (Exclude DROPS)
        3. If actual_count != target_count, Record FAILURE
        
        Note: The optimizer stores targets in self.targets as TargetConstraint objects.
        """
        result = ValidationResult(check_name="CHECK_USER_TARGETS", passed=True)
        
        # Get target constraints - stored as TargetConstraint objects
        if not hasattr(optimizer, 'targets') or not optimizer.targets:
            result.details['info'] = "No user targets defined"
            return result
        
        target_count = 0
        for target in optimizer.targets:
            panel = target.panel
            angle = target.angle
            expected_count = target.count
            
            if panel >= optimizer.n_panels:
                result.failures.append(ValidationFailure(
                    check_name="CHECK_USER_TARGETS",
                    message=f"Target panel {panel} out of bounds"
                ))
                result.passed = False
                continue
            
            # Count occurrences of angle in solution (exclude DROPs)
            # Only count within the panel's actual thickness
            thickness = optimizer.panel_thicknesses[panel]
            actual_count = 0
            for row in range(thickness):
                val = optimizer.solution_matrix[panel, row]
                if val != Angle.DROP and val == angle:
                    actual_count += 1
            
            if actual_count != expected_count:
                result.failures.append(ValidationFailure(
                    check_name="CHECK_USER_TARGETS",
                    message=f"Target Mismatch P{panel} Angle {ANGLE_DISPLAY.get(angle, angle)}. Expected {expected_count}, Got {actual_count}"
                ))
                result.passed = False
            
            target_count += 1
        
        result.details['targets_checked'] = target_count
        return result
    
    # =========================================================================
    # ALGORITHM 3: CHECK_PHYSICS_IDENTITY
    # =========================================================================
    
    def _check_physics_identity(self, optimizer) -> ValidationResult:
        """
        ALGORITHM 3: CHECK_PHYSICS_IDENTITY(optimizer)
        
        1. Loop p from 0 to n_panels-2
        2. Loop r from 0 to max_plies-1
        3. Let val_curr = X[p, r], val_next = X[p+1, r]
        4. Rule: If val_next != DROP, then val_curr MUST equal val_next
           (Physics: A ply cannot change angle or appear from nothing)
        5. If fail, Record FAILURE
        """
        result = ValidationResult(check_name="CHECK_PHYSICS_IDENTITY", passed=True)
        
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        violations_found = 0
        
        for p in range(n_panels - 1):
            for r in range(max_plies):
                val_curr = optimizer.solution_matrix[p, r]
                val_next = optimizer.solution_matrix[p + 1, r]
                
                # Rule: If val_next != DROP, then val_curr MUST equal val_next
                if val_next != Angle.DROP:
                    if val_curr != val_next:
                        result.failures.append(ValidationFailure(
                            check_name="CHECK_PHYSICS_IDENTITY",
                            message=f"Identity Violation at P{p}->P{p+1} Row {r}. P{p}={ANGLE_DISPLAY.get(val_curr, val_curr)}, P{p+1}={ANGLE_DISPLAY.get(val_next, val_next)}"
                        ))
                        result.passed = False
                        violations_found += 1
        
        result.details['violations_found'] = violations_found
        result.details['transitions_checked'] = (n_panels - 1) * max_plies
        return result
    
    # =========================================================================
    # ALGORITHM 4: CHECK_SYMMETRY_ROBUST
    # =========================================================================
    
    def _check_symmetry_robust(self, optimizer) -> ValidationResult:
        """
        ALGORITHM 4: CHECK_SYMMETRY_ROBUST(optimizer)
        
        NOTE: Symmetry applies to the **Active Laminate**, not the Grid Rows.
        
        1. Loop p from 0 to n_panels-1
        2. Extract stack = [val for val in column if val != DROP]
        3. Check: stack == stack[::-1] (Reverse equality)
        4. If fail, Record FAILURE: "Asymmetry in Panel {p}"
        """
        result = ValidationResult(check_name="CHECK_SYMMETRY_ROBUST", passed=True)
        
        # Check if symmetry is enabled in config
        if hasattr(optimizer, 'config') and not getattr(optimizer.config.symmetry, "enabled", False):
            result.details['info'] = "Symmetry constraint disabled in config"
            return result
        
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        asymmetric_panels = []
        
        for p in range(n_panels):
            # Extract the ACTIVE laminate (exclude DROPs)
            stack = []
            for r in range(max_plies):
                val = optimizer.solution_matrix[p, r]
                if val != Angle.DROP:
                    stack.append(val)
            
            # Check: stack == stack[::-1] (reverse equality)
            if stack != stack[::-1]:
                result.failures.append(ValidationFailure(
                    check_name="CHECK_SYMMETRY_ROBUST",
                    message=f"Asymmetry in Panel {p}. Stack: {[ANGLE_DISPLAY.get(v, v) for v in stack]}"
                ))
                result.passed = False
                asymmetric_panels.append(p)
        
        result.details['panels_checked'] = n_panels
        result.details['asymmetric_panels'] = asymmetric_panels
        return result
    
    # =========================================================================
    # ALGORITHM 5: CHECK_BALANCE
    # =========================================================================
    
    def _check_balance(self, optimizer) -> ValidationResult:
        """
        ALGORITHM 5: CHECK_BALANCE(optimizer)
        
        1. Loop p
        2. Count n_plus45 and n_minus45
        3. If n_plus45 != n_minus45, Record FAILURE
        """
        result = ValidationResult(check_name="CHECK_BALANCE", passed=True)
        
        # Check if balance is enabled in config
        if hasattr(optimizer, 'config') and not getattr(optimizer.config.balance, "enabled", False):
            result.details['info'] = "Balance constraint disabled in config"
            return result
        
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        imbalanced_panels = []
        
        for p in range(n_panels):
            n_plus45 = 0
            n_minus45 = 0
            
            # Count +45 and -45 in the panel (entire row, handling DROPs)
            for r in range(max_plies):
                val = optimizer.solution_matrix[p, r]
                if val == Angle.DEG_45:
                    n_plus45 += 1
                elif val == Angle.DEG_M45:
                    n_minus45 += 1
            
            if n_plus45 != n_minus45:
                result.failures.append(ValidationFailure(
                    check_name="CHECK_BALANCE",
                    message=f"Imbalance in Panel {p}. +45:{n_plus45} vs -45:{n_minus45}"
                ))
                result.passed = False
                imbalanced_panels.append((p, n_plus45, n_minus45))
        
        result.details['panels_checked'] = n_panels
        result.details['imbalanced_panels'] = imbalanced_panels
        return result
    
    # =========================================================================
    # ALGORITHM 6: CHECK_DISTRIBUTED_SPACING
    # =========================================================================
    
    def _check_distributed_spacing(self, optimizer) -> ValidationResult:
        """
        ALGORITHM 6: CHECK_DISTRIBUTED_SPACING(optimizer)
        
        1. Only run if strategy is DISTRIBUTED
        2. Loop transition p -> p+1
        3. Find dropped_indices = [r for r in rows if X[p,r]!=DROP and X[p+1,r]==DROP]
        4. Sort dropped_indices
        5. Loop i from 0 to len(dropped_indices)-2
        6. Diff = dropped_indices[i+1] - dropped_indices[i]
        7. If Diff < 2, check if they are SYMMETRIC PAIRS:
           - Symmetric pairs (where j == max_plies - 1 - i) are ALLOWED
           - Non-symmetric adjacent drops are VIOLATIONS
        
        v4.2 UPDATE: Allow symmetric pair drops near the center of the laminate.
        When symmetry is enforced, drops at position i and its mirror (max_plies-1-i)
        must occur together. Near the center, these positions are adjacent, which is
        physically necessary and NOT a stress concentration concern.
        """
        result = ValidationResult(check_name="CHECK_DISTRIBUTED_SPACING", passed=True)
        
        # Only run if strategy is DISTRIBUTED
        strategy_name = optimizer.strategy.name if hasattr(optimizer, 'strategy') else ""
        if strategy_name != "DISTRIBUTED":
            result.details['info'] = f"Skipped (Strategy is {strategy_name}, not DISTRIBUTED)"
            return result
        
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        spacing_violations = []
        symmetric_pairs_allowed = 0
        
        # Loop each transition p -> p+1
        for p in range(n_panels - 1):
            # Find dropped_indices at this transition
            dropped_indices = []
            for r in range(max_plies):
                val_curr = optimizer.solution_matrix[p, r]
                val_next = optimizer.solution_matrix[p + 1, r]
                
                # A ply is "dropped at this interface" if it exists in p but not in p+1
                if val_curr != Angle.DROP and val_next == Angle.DROP:
                    dropped_indices.append(r)
            
            # Sort dropped_indices
            dropped_indices.sort()
            
            # Check spacing: Loop i from 0 to len-2
            for i in range(len(dropped_indices) - 1):
                idx_i = dropped_indices[i]
                idx_j = dropped_indices[i + 1]
                diff = idx_j - idx_i
                
                # If Diff < 2, check if they are symmetric pairs
                if diff < 2:
                    # Check if idx_i and idx_j are symmetric pairs
                    # Symmetric condition: idx_j == max_plies - 1 - idx_i
                    is_symmetric_pair = (idx_j == max_plies - 1 - idx_i)
                    
                    if is_symmetric_pair:
                        # v4.2: Symmetric pair drops are ALLOWED
                        # These are physically required when enforcing symmetry
                        symmetric_pairs_allowed += 1
                    else:
                        # Non-symmetric adjacent drops are violations
                        result.failures.append(ValidationFailure(
                            check_name="CHECK_DISTRIBUTED_SPACING",
                            message=f"Spacing Violation at P{p}->P{p+1}. Drops at {idx_i} and {idx_j} are too close (Diff={diff})"
                        ))
                        result.passed = False
                        spacing_violations.append((p, idx_i, idx_j, diff))
        
        result.details['transitions_checked'] = n_panels - 1
        result.details['spacing_violations'] = spacing_violations
        result.details['symmetric_pairs_allowed'] = symmetric_pairs_allowed
        return result
    
    # =========================================================================
    # REPORT PRINTING
    # =========================================================================
    
    def _print_report(self, report: ValidationReport) -> None:
        """Print a formatted validation report to stdout."""
        
        print("\n" + "═" * 75)
        print("║" + " " * 20 + "SST VALIDATOR REPORT" + " " * 32 + "║")
        print("║" + " " * 15 + "Symmetric-Aware Inspector v1.1" + " " * 27 + "║")
        print("═" * 75)
        
        print(f"\n📋 SOLUTION DETAILS:")
        print(f"   Optimizer: {report.optimizer_name}")
        print(f"   Strategy:  {report.strategy}")
        
        print(f"\n📊 SUMMARY:")
        print(f"   Total Checks:  {report.total_checks}")
        print(f"   Passed:        {report.passed_checks}")
        print(f"   Failed:        {report.failed_checks}")
        
        overall_status = "✅ ALL CHECKS PASSED" if report.all_passed else "❌ SOME CHECKS FAILED"
        print(f"\n   Status: {overall_status}")
        
        print(f"\n{'─' * 75}")
        print("CHECK RESULTS:")
        print(f"{'─' * 75}")
        
        for check_name, result in report.results.items():
            status_icon = "✅" if result.passed else "❌"
            failure_info = f" ({len(result.failures)} failures)" if result.failures else ""
            info = result.details.get('info', '')
            info_str = f" [{info}]" if info else ""
            
            print(f"  {status_icon} {check_name:<30}{failure_info}{info_str}")
        
        if report.all_failures:
            print(f"\n{'─' * 75}")
            print("FAILURE DETAILS:")
            print(f"{'─' * 75}")
            
            for failure in report.all_failures:
                print(f"  ❌ {failure.check_name}:")
                print(f"     {failure.message}")
        
        print(f"\n{'═' * 75}")
        
        if report.all_passed:
            print("🎉 VALIDATION SUCCESSFUL - Solution is COMPLIANT")
        else:
            print("⚠️  VALIDATION FAILED - Review failures above")
        
        print("═" * 75 + "\n")


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def validate_solution(optimizer, verbose: bool = True) -> Dict[str, Any]:
    """
    Convenience function to validate an optimizer solution.
    
    Args:
        optimizer: CompositeOptimizer instance with a solved solution
        verbose: If True, print validation report to stdout
    
    Returns:
        Dictionary containing validation results
    """
    validator = SSTValidator(verbose=verbose)
    report = validator.validate(optimizer)
    return report.to_dict()


def quick_validate(optimizer) -> bool:
    """
    Quick validation - returns True if all checks pass.
    
    Args:
        optimizer: CompositeOptimizer instance with a solved solution
    
    Returns:
        True if all validation checks pass, False otherwise
    """
    validator = SSTValidator(verbose=False)
    report = validator.validate(optimizer)
    return report.all_passed


# =============================================================================
# MODULE ENTRY POINT (for testing)
# =============================================================================

if __name__ == "__main__":
    print("SST Validator - The Strict Inspector")
    print("This module provides external validation for CompositeOptimizer solutions.")
    print("\nUsage:")
    print("  from sst_validator import SSTValidator")
    print("  validator = SSTValidator()")
    print("  report = validator.validate(optimizer)")
    print("  if report.all_passed:")
    print("      print('Solution is valid!')")
