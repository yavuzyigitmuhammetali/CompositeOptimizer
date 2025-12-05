from dataclasses import dataclass, field
from typing import Any, Dict, List

from ..core.constants import ANGLE_DISPLAY, ANGLE_VALUES, Angle
from ..core.strategies import DropStrategy


# =============================================================================
# VALIDATION (SSTValidator consolidated)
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


class SSTValidator:
    """
    Rigorous External Validator for CompositeOptimizer Solutions.
    
    This validator performs independent verification of optimizer solutions
    using exact algorithms to ensure correctness of:
    - User constraints (locks, targets)
    - Physical constraints (identity, continuity)
    - Engineering rules (symmetry, balance)
    - Strategy-specific rules (distributed spacing)
    - Disorientation (optional soft/advisory)
    """
    
    def __init__(self, verbose: bool = True, enforce_disorientation: bool = True):
        """
        Initialize the validator.
        
        Args:
            verbose: If True, print validation report to stdout
            enforce_disorientation: If True, include disorientation check
        """
        self.verbose = verbose
        self.enforce_disorientation = enforce_disorientation
    
    def validate(self, optimizer) -> ValidationReport:
        """
        Perform complete validation of an optimizer solution.
        
        Args:
            optimizer: CompositeOptimizer instance with a solved solution
        
        Returns:
            ValidationReport containing all check results
        """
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
        
        checks = [
            ("CHECK_USER_LOCKS", self._check_user_locks),
            ("CHECK_USER_TARGETS", self._check_user_targets),
            ("CHECK_PHYSICS_IDENTITY", self._check_physics_identity),
            ("CHECK_SYMMETRY_ROBUST", self._check_symmetry_robust),
            ("CHECK_BALANCE", self._check_balance),
            ("CHECK_DISTRIBUTED_SPACING", self._check_distributed_spacing),
        ]
        
        if self.enforce_disorientation:
            checks.append(("CHECK_DISORIENTATION", self._check_disorientation))
        
        for check_name, check_func in checks:
            result = check_func(optimizer)
            report.results[check_name] = result
            report.total_checks += 1
            
            if result.passed:
                report.passed_checks += 1
            else:
                report.failed_checks += 1
                report.all_failures.extend(result.failures)
        
        if self.verbose:
            self._print_report(report)
        
        return report
    
    # =========================================================================
    # ALGORITHM 1: CHECK_USER_LOCKS
    # =========================================================================
    
    def _check_user_locks(self, optimizer) -> ValidationResult:
        """Verify all user locks are honored."""
        result = ValidationResult(check_name="CHECK_USER_LOCKS", passed=True)
        
        if not hasattr(optimizer, 'locks') or not optimizer.locks:
            result.details['info'] = "No user locks defined"
            return result
        
        lock_count = 0
        for lock in optimizer.locks:
            panel = lock.panel
            row = lock.ply_index
            expected_angle = lock.angle
            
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
        """Verify that target counts are met."""
        result = ValidationResult(check_name="CHECK_USER_TARGETS", passed=True)
        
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
            
            actual_count = 0
            for row in range(optimizer.max_plies):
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
        """Ensure no angle mutation across existing plies."""
        result = ValidationResult(check_name="CHECK_PHYSICS_IDENTITY", passed=True)
        
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        for p in range(n_panels - 1):
            for r in range(max_plies):
                val_curr = optimizer.solution_matrix[p, r]
                val_next = optimizer.solution_matrix[p + 1, r]
                
                if val_next != Angle.DROP and val_curr != val_next:
                    result.failures.append(ValidationFailure(
                        check_name="CHECK_PHYSICS_IDENTITY",
                        message=f"Identity Violation at P{p}->P{p+1} Row {r}. P{p}={ANGLE_DISPLAY.get(val_curr, val_curr)}, P{p+1}={ANGLE_DISPLAY.get(val_next, val_next)}"
                    ))
                    result.passed = False
        
        result.details['transitions_checked'] = (n_panels - 1) * max_plies
        return result
    
    # =========================================================================
    # ALGORITHM 4: CHECK_SYMMETRY_ROBUST
    # =========================================================================
    
    def _check_symmetry_robust(self, optimizer) -> ValidationResult:
        """Check symmetry on the active laminate (ignoring DROPs)."""
        result = ValidationResult(check_name="CHECK_SYMMETRY_ROBUST", passed=True)
        
        if hasattr(optimizer, 'config') and not getattr(optimizer.config.symmetry, "enabled", False):
            result.details['info'] = "Symmetry constraint disabled in config"
            return result
        
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        asymmetric_panels = []
        
        for p in range(n_panels):
            stack = []
            for r in range(max_plies):
                val = optimizer.solution_matrix[p, r]
                if val != Angle.DROP:
                    stack.append(val)
            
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
        """Check +45/-45 balance per panel."""
        result = ValidationResult(check_name="CHECK_BALANCE", passed=True)
        
        if hasattr(optimizer, 'config') and not getattr(optimizer.config.balance, "enabled", False):
            result.details['info'] = "Balance constraint disabled in config"
            return result
        
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        imbalanced_panels = []
        
        for p in range(n_panels):
            n_plus45 = 0
            n_minus45 = 0
            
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
        """Verify 1-in-4 style spacing per transition for DISTRIBUTED strategy."""
        result = ValidationResult(check_name="CHECK_DISTRIBUTED_SPACING", passed=True)
        
        strategy_name = optimizer.strategy.name if hasattr(optimizer, 'strategy') else ""
        if strategy_name != DropStrategy.DISTRIBUTED.name:
            result.details['info'] = f"Skipped (Strategy is {strategy_name}, not DISTRIBUTED)"
            return result
        
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        spacing_violations = []
        symmetric_pairs_allowed = 0
        
        for p in range(n_panels - 1):
            dropped_indices = []
            for r in range(max_plies):
                val_curr = optimizer.solution_matrix[p, r]
                val_next = optimizer.solution_matrix[p + 1, r]
                
                if val_curr != Angle.DROP and val_next == Angle.DROP:
                    dropped_indices.append(r)
            
            dropped_indices.sort()
            
            for i in range(len(dropped_indices) - 1):
                idx_i = dropped_indices[i]
                idx_j = dropped_indices[i + 1]
                diff = idx_j - idx_i
                
                if diff < 2:
                    is_symmetric_pair = (idx_j == max_plies - 1 - idx_i)
                    
                    if is_symmetric_pair:
                        symmetric_pairs_allowed += 1
                    else:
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
    # ALGORITHM 7: CHECK_DISORIENTATION (ADVISORY)
    # =========================================================================
    
    def _check_disorientation(self, optimizer) -> ValidationResult:
        """Advisory disorientation check (> max delta between adjacent plies)."""
        result = ValidationResult(check_name="CHECK_DISORIENTATION", passed=True)
        
        max_delta = getattr(optimizer.config, "disorientation_max", 45)
        n_panels = optimizer.n_panels
        max_plies = optimizer.max_plies
        
        violations = []
        for p in range(n_panels):
            for i in range(max_plies - 1):
                a1 = optimizer.solution_matrix[p, i]
                a2 = optimizer.solution_matrix[p, i + 1]
                if a1 == Angle.DROP or a2 == Angle.DROP:
                    continue
                delta = abs(ANGLE_VALUES[a1] - ANGLE_VALUES[a2])
                if delta > max_delta:
                    violations.append((p, i, a1, a2, delta))
                    result.failures.append(ValidationFailure(
                        check_name="CHECK_DISORIENTATION",
                        message=f"P{p} Ply {i}->{i+1} delta {delta}° ({ANGLE_DISPLAY[a1]} -> {ANGLE_DISPLAY[a2]})",
                        severity="WARNING"
                    ))
                    result.passed = False
        
        result.details['violations'] = violations
        result.details['max_delta'] = max_delta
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
        
        overall_status = "✅ ALL CHECKS PASSED" if report.all_passed else "⚠️  CHECKS FLAGGED"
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
            print("⚠️  VALIDATION FLAGGED ISSUES - See above")
        
        print("═" * 75 + "\n")


def validate_solution(optimizer, verbose: bool = True, enforce_disorientation: bool = True) -> Dict[str, Any]:
    """Convenience function to validate an optimizer solution."""
    validator = SSTValidator(verbose=verbose, enforce_disorientation=enforce_disorientation)
    report = validator.validate(optimizer)
    return report.to_dict()


def quick_validate(optimizer) -> bool:
    """Quick validation - returns True if all checks pass."""
    validator = SSTValidator(verbose=False, enforce_disorientation=True)
    report = validator.validate(optimizer)
    return report.all_passed
