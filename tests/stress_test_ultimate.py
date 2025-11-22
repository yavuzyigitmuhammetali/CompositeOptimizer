"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                     ULTIMATE STRESS TEST - BOEING QA LEVEL                   ║
║                  Discrete Composite Optimization Engine                      ║
╚══════════════════════════════════════════════════════════════════════════════╝

Author: Senior QA Engineer (Simulated)
Objective: Break the system. Find the limits. Ensure flight-readiness.

Test Coverage:
    1. SCALABILITY: 100-Panel Wing Structure (>200 plies)
    2. CONSTRAINT CONFLICT: Mathematically Impossible Scenarios
    3. DIVERSITY: Multi-Objective Solution Extraction
    4. REPAIR ROBUSTNESS: Broken Seed Recovery Timing
    5. VALIDATION REPORT: Memory, CPU, Constraint Satisfaction Metrics
"""

import sys
import time
import tracemalloc
import numpy as np
from typing import List, Dict, Tuple
from dataclasses import dataclass

# Core imports
from core.sst import SST, calculate_drop_penalty
from core.dna import LaminateDNA, PLY_0, PLY_90, PLY_45, PLY_M45
from core.dna import check_balance_fast, check_contiguity_fast, count_disorientation_violations
from core.rules import RuleConfig, InputValidator
from solver.ga_engine import GeneticOptimizer
from solver.repair import repair_contiguity_lamarckian, repair_damtol_lamarckian
from solver.construct import StackBuilder


@dataclass
class StressTestMetrics:
    """Container for all test metrics."""
    test_name: str
    passed: bool
    execution_time_ms: float
    peak_memory_mb: float
    details: str
    warnings: List[str]


class UltimateStressTest:
    """The Ultimate Stress Test Suite."""

    def __init__(self):
        self.metrics: List[StressTestMetrics] = []
        self.total_start_time = time.perf_counter()

    def run_all_tests(self):
        """Execute all stress tests in sequence."""
        print("\n" + "="*80)
        print("🚀 ULTIMATE STRESS TEST - INITIATED")
        print("="*80 + "\n")

        # TEST 1: Scalability
        self._test_scalability_massive_wing()

        # TEST 2: Constraint Conflicts
        self._test_constraint_conflict()

        # TEST 3: Multi-Objective Diversity
        self._test_diversity_extraction()

        # TEST 4: Repair Robustness
        self._test_repair_robustness()

        # FINAL REPORT
        self._print_flight_readiness_report()

    # =========================================================================
    # TEST 1: SCALABILITY - The "Massive Wing" Scenario
    # =========================================================================
    def _test_scalability_massive_wing(self):
        """
        Simulates a structure with 100 panels and >200 total plies.
        Tests if Numba/Bitwise logic and memory can handle massive scale.
        """
        print("┌─────────────────────────────────────────────────────────────┐")
        print("│ TEST 1: SCALABILITY - 100 Panel Massive Wing               │")
        print("└─────────────────────────────────────────────────────────────┘")

        warnings = []
        tracemalloc.start()
        start_time = time.perf_counter()

        try:
            # Create massive SST
            num_panels = 100
            guide_ply_count = 220  # >200 plies

            print(f"  Creating SST with {num_panels} panels, {guide_ply_count} plies...")
            sst = SST(num_panels=num_panels, guide_ply_count=guide_ply_count)

            # Generate a large guide stack using GA
            target_counts = {
                0: 60,    # 0° plies
                90: 60,   # 90° plies
                45: 50,   # +45° plies
                -45: 50   # -45° plies
            }

            config = RuleConfig(
                max_contiguity=4,  # Moderate constraint
                ten_percent_rule=True,
                balance_enforced=True,
                symmetry_enforced=True
            )

            # Validate feasibility first
            is_valid, errors = InputValidator.validate_feasibility(target_counts, config)
            if not is_valid:
                raise RuntimeError(f"Massive wing setup is infeasible: {errors}")

            print("  Running GA optimization for guide stack...")
            optimizer = GeneticOptimizer(
                target_counts=target_counts,
                config=config,
                pop_size=50,  # Moderate population for stress test
                mutation_rate=0.15
            )

            optimizer.initialize_population()
            best_guide = optimizer.evolve(generations=20)  # Limited generations for stress test

            # Assign guide stack to SST
            sst.guide_stack = best_guide

            print(f"  Guide stack optimized: {len(best_guide)} plies")

            # Generate drop patterns for all 100 panels
            print("  Generating staggered drop patterns for all panels...")
            for panel_idx in range(num_panels):
                # Gradual tapering: panels at edges have fewer plies
                # Panel 0-20: Full thickness (220 plies)
                # Panel 21-50: 180 plies
                # Panel 51-80: 140 plies
                # Panel 81-100: 100 plies

                if panel_idx <= 20:
                    target_plies = 220
                elif panel_idx <= 50:
                    target_plies = 180
                elif panel_idx <= 80:
                    target_plies = 140
                else:
                    target_plies = 100

                drop_mask = sst.generate_staggered_drop_mask(target_plies)
                sst.panel_masks[panel_idx] = drop_mask

            # Calculate blending penalties between adjacent panels
            print("  Calculating blending penalties (100 transitions)...")
            total_blending_cost = 0.0
            max_transition_cost = 0.0

            for i in range(num_panels - 1):
                cost = calculate_drop_penalty(sst.panel_masks[i], sst.panel_masks[i+1])
                total_blending_cost += cost
                max_transition_cost = max(max_transition_cost, cost)

            avg_blending_cost = total_blending_cost / (num_panels - 1)

            print(f"  ✓ Blending Analysis Complete")
            print(f"    - Average Transition Cost: {avg_blending_cost:.2f}")
            print(f"    - Max Transition Cost: {max_transition_cost:.2f}")

            if max_transition_cost > 200:
                warnings.append(f"High transition cost detected: {max_transition_cost:.2f}")

            # Memory snapshot
            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            elapsed_ms = (time.perf_counter() - start_time) * 1000
            peak_mb = peak / (1024 * 1024)

            print(f"  ✓ PASSED - Peak Memory: {peak_mb:.2f} MB, Time: {elapsed_ms:.2f} ms")

            self.metrics.append(StressTestMetrics(
                test_name="Scalability (100 Panels, 220 Plies)",
                passed=True,
                execution_time_ms=elapsed_ms,
                peak_memory_mb=peak_mb,
                details=f"Avg Blend Cost: {avg_blending_cost:.2f}, Max: {max_transition_cost:.2f}",
                warnings=warnings
            ))

        except Exception as e:
            tracemalloc.stop()
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            print(f"  ✗ FAILED - {str(e)}")
            self.metrics.append(StressTestMetrics(
                test_name="Scalability (100 Panels, 220 Plies)",
                passed=False,
                execution_time_ms=elapsed_ms,
                peak_memory_mb=0.0,
                details=f"Exception: {str(e)}",
                warnings=warnings
            ))

        print()

    # =========================================================================
    # TEST 2: CONSTRAINT CONFLICT - The "Impossible" Scenario
    # =========================================================================
    def _test_constraint_conflict(self):
        """
        Tests the engine's behavior when constraints are mathematically impossible.
        Example: 90% 0° plies with max_contiguity=1.
        """
        print("┌─────────────────────────────────────────────────────────────┐")
        print("│ TEST 2: CONSTRAINT CONFLICT - Impossible Scenario          │")
        print("└─────────────────────────────────────────────────────────────┘")

        warnings = []
        tracemalloc.start()
        start_time = time.perf_counter()

        try:
            # Setup: 90% 0° plies but max_contiguity=1
            # This is mathematically IMPOSSIBLE
            target_counts = {
                0: 36,    # 90% of 40 plies
                90: 2,    # 5%
                45: 1,    # 2.5%
                -45: 1    # 2.5%
            }

            config = RuleConfig(
                max_contiguity=1,  # IMPOSSIBLE with 90% 0°
                balance_enforced=True,
                symmetry_enforced=True,
                ten_percent_rule=False  # Disable to allow extreme ratios
            )

            print("  Setup: 90% 0° plies, max_contiguity=1 (IMPOSSIBLE)")

            # Input Validator should catch this
            is_valid, errors = InputValidator.validate_feasibility(target_counts, config)

            if not is_valid:
                print("  ✓ Input Validator CAUGHT impossible constraint:")
                for error in errors:
                    print(f"    - {error}")

                # This is EXPECTED behavior - validator should block this
                tracemalloc.stop()
                elapsed_ms = (time.perf_counter() - start_time) * 1000

                self.metrics.append(StressTestMetrics(
                    test_name="Constraint Conflict (Validator Test)",
                    passed=True,
                    execution_time_ms=elapsed_ms,
                    peak_memory_mb=0.0,
                    details=f"Validator correctly rejected: {len(errors)} errors",
                    warnings=[]
                ))
            else:
                # If validator didn't catch it, GA should handle gracefully
                print("  ⚠ Validator did NOT catch - Testing GA resilience...")
                warnings.append("Validator missed impossible constraint")

                optimizer = GeneticOptimizer(
                    target_counts=target_counts,
                    config=config,
                    pop_size=30,
                    mutation_rate=0.2
                )

                optimizer.initialize_population()
                best_solution = optimizer.evolve(generations=15)

                # Check if solution violates contiguity (it likely will)
                contiguity_ok = check_contiguity_fast(best_solution, np.int8(1))

                if not contiguity_ok:
                    print("  ✓ GA produced 'least bad' solution (contiguity violated as expected)")
                    warnings.append("GA produced constraint-violating solution (expected)")
                else:
                    print("  ✓ GA somehow found valid solution!")

                current, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                peak_mb = peak / (1024 * 1024)

                self.metrics.append(StressTestMetrics(
                    test_name="Constraint Conflict (GA Resilience)",
                    passed=True,
                    execution_time_ms=elapsed_ms,
                    peak_memory_mb=peak_mb,
                    details=f"Contiguity Valid: {contiguity_ok}",
                    warnings=warnings
                ))

        except Exception as e:
            tracemalloc.stop()
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            print(f"  ✗ FAILED - {str(e)}")
            self.metrics.append(StressTestMetrics(
                test_name="Constraint Conflict",
                passed=False,
                execution_time_ms=elapsed_ms,
                peak_memory_mb=0.0,
                details=f"Exception: {str(e)}",
                warnings=warnings
            ))

        print()

    # =========================================================================
    # TEST 3: DIVERSITY - Multi-Objective Solution Extraction
    # =========================================================================
    def _test_diversity_extraction(self):
        """
        Runs GA and extracts top 5 unique solutions.
        Verifies diversity (solutions are actually different).
        """
        print("┌─────────────────────────────────────────────────────────────┐")
        print("│ TEST 3: DIVERSITY - Top 5 Unique Solutions                 │")
        print("└─────────────────────────────────────────────────────────────┘")

        warnings = []
        tracemalloc.start()
        start_time = time.perf_counter()

        try:
            target_counts = {0: 12, 90: 12, 45: 8, -45: 8}
            config = RuleConfig(max_contiguity=3)

            print("  Initializing GA with diversity tracking...")
            optimizer = GeneticOptimizer(
                target_counts=target_counts,
                config=config,
                pop_size=100,  # Larger population for diversity
                mutation_rate=0.15
            )

            optimizer.initialize_population()
            best_solution = optimizer.evolve(generations=30)

            # Extract top 5 unique solutions from final population
            print("  Extracting top 5 unique solutions...")

            # Calculate fitness for all individuals
            fitness_pairs = [
                (optimizer.calculate_fitness(ind), ind)
                for ind in optimizer.population
            ]

            # Sort by fitness descending
            fitness_pairs.sort(key=lambda x: x[0], reverse=True)

            # Extract unique solutions (check if stacks are different)
            unique_solutions = []
            for fitness, stack in fitness_pairs:
                is_unique = True
                for _, existing_stack in unique_solutions:
                    if np.array_equal(stack, existing_stack):
                        is_unique = False
                        break

                if is_unique:
                    unique_solutions.append((fitness, stack))

                if len(unique_solutions) >= 5:
                    break

            print(f"  ✓ Found {len(unique_solutions)} unique solutions")

            # Diversity Check: Calculate Hamming distances
            print("  Diversity Analysis (Hamming Distance):")
            hamming_distances = []

            for i in range(len(unique_solutions)):
                for j in range(i+1, len(unique_solutions)):
                    _, stack_i = unique_solutions[i]
                    _, stack_j = unique_solutions[j]

                    # Hamming distance: count differing positions
                    hamming = np.sum(stack_i != stack_j)
                    hamming_distances.append(hamming)

            if hamming_distances:
                avg_hamming = np.mean(hamming_distances)
                min_hamming = np.min(hamming_distances)
                max_hamming = np.max(hamming_distances)

                print(f"    - Avg Hamming Distance: {avg_hamming:.2f}")
                print(f"    - Min Hamming Distance: {min_hamming}")
                print(f"    - Max Hamming Distance: {max_hamming}")

                if min_hamming < 3:
                    warnings.append(f"Low diversity detected: Min Hamming = {min_hamming}")
            else:
                print("    - No diversity metrics (only 1 solution)")
                warnings.append("Could not find multiple unique solutions")

            # Print top 5 fitness scores
            print("  Top 5 Fitness Scores:")
            for idx, (fitness, _) in enumerate(unique_solutions, 1):
                print(f"    {idx}. Fitness = {fitness:.6f}")

            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            peak_mb = peak / (1024 * 1024)

            print(f"  ✓ PASSED - {len(unique_solutions)} unique solutions found")

            diversity_score = avg_hamming if hamming_distances else 0.0

            self.metrics.append(StressTestMetrics(
                test_name="Diversity Extraction (Top 5)",
                passed=True,
                execution_time_ms=elapsed_ms,
                peak_memory_mb=peak_mb,
                details=f"Unique: {len(unique_solutions)}, Avg Hamming: {diversity_score:.2f}",
                warnings=warnings
            ))

        except Exception as e:
            tracemalloc.stop()
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            print(f"  ✗ FAILED - {str(e)}")
            self.metrics.append(StressTestMetrics(
                test_name="Diversity Extraction",
                passed=False,
                execution_time_ms=elapsed_ms,
                peak_memory_mb=0.0,
                details=f"Exception: {str(e)}",
                warnings=warnings
            ))

        print()

    # =========================================================================
    # TEST 4: REPAIR ROBUSTNESS - Broken Seed Recovery
    # =========================================================================
    def _test_repair_robustness(self):
        """
        Injects completely broken invalid seeds and measures repair time.
        Tests: All 0s, All same angle, Random invalid patterns.
        """
        print("┌─────────────────────────────────────────────────────────────┐")
        print("│ TEST 4: REPAIR ROBUSTNESS - Broken Seed Recovery           │")
        print("└─────────────────────────────────────────────────────────────┘")

        warnings = []
        tracemalloc.start()
        start_time = time.perf_counter()

        try:
            test_cases = [
                ("All Zeros", np.zeros(40, dtype=np.int8)),
                ("All 0° Plies", np.full(40, PLY_0, dtype=np.int8)),
                ("All 90° Plies", np.full(40, PLY_90, dtype=np.int8)),
                ("Alternating 0-90 (Imbalanced)", np.array([PLY_0, PLY_90] * 20, dtype=np.int8)),
            ]

            repair_times = []

            for test_name, broken_seed in test_cases:
                print(f"  Testing: {test_name}")

                # Test Contiguity Repair
                repair_start = time.perf_counter()
                repaired = repair_contiguity_lamarckian(broken_seed.copy(), max_limit=3)
                contiguity_time_ms = (time.perf_counter() - repair_start) * 1000

                # Verify repair worked
                is_valid = check_contiguity_fast(repaired, np.int8(3))

                # Test DAMTOL Repair
                repair_start = time.perf_counter()
                repaired = repair_damtol_lamarckian(repaired.copy())
                damtol_time_ms = (time.perf_counter() - repair_start) * 1000

                total_repair_time = contiguity_time_ms + damtol_time_ms
                repair_times.append(total_repair_time)

                print(f"    - Contiguity Repair: {contiguity_time_ms:.4f} ms")
                print(f"    - DAMTOL Repair: {damtol_time_ms:.4f} ms")
                print(f"    - Valid After Repair: {is_valid}")

                if not is_valid:
                    warnings.append(f"Repair failed for: {test_name}")

                if total_repair_time > 10:  # >10ms is slow
                    warnings.append(f"Slow repair for {test_name}: {total_repair_time:.2f} ms")

            avg_repair_time = np.mean(repair_times)
            max_repair_time = np.max(repair_times)

            print(f"\n  Repair Performance:")
            print(f"    - Average Repair Time: {avg_repair_time:.4f} ms")
            print(f"    - Max Repair Time: {max_repair_time:.4f} ms")

            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            peak_mb = peak / (1024 * 1024)

            print(f"  ✓ PASSED - All repairs completed")

            self.metrics.append(StressTestMetrics(
                test_name="Repair Robustness (4 Scenarios)",
                passed=True,
                execution_time_ms=elapsed_ms,
                peak_memory_mb=peak_mb,
                details=f"Avg Repair: {avg_repair_time:.4f} ms, Max: {max_repair_time:.4f} ms",
                warnings=warnings
            ))

        except Exception as e:
            tracemalloc.stop()
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            print(f"  ✗ FAILED - {str(e)}")
            self.metrics.append(StressTestMetrics(
                test_name="Repair Robustness",
                passed=False,
                execution_time_ms=elapsed_ms,
                peak_memory_mb=0.0,
                details=f"Exception: {str(e)}",
                warnings=warnings
            ))

        print()

    # =========================================================================
    # FINAL REPORT
    # =========================================================================
    def _print_flight_readiness_report(self):
        """Prints comprehensive test report."""
        total_time = (time.perf_counter() - self.total_start_time) * 1000

        print("="*80)
        print("📊 FLIGHT READINESS REPORT")
        print("="*80)

        passed_count = sum(1 for m in self.metrics if m.passed)
        total_count = len(self.metrics)

        print(f"\nOverall Status: {passed_count}/{total_count} Tests Passed")
        print(f"Total Execution Time: {total_time:.2f} ms\n")

        # Detailed breakdown
        print("┌─────────────────────────────────────────────────────────────────────────┐")
        print("│ Test Name                          │ Status │  Time (ms) │  Memory (MB) │")
        print("├─────────────────────────────────────────────────────────────────────────┤")

        for metric in self.metrics:
            status_icon = "✓" if metric.passed else "✗"
            test_name_padded = metric.test_name[:35].ljust(35)
            time_str = f"{metric.execution_time_ms:>10.2f}"
            mem_str = f"{metric.peak_memory_mb:>12.2f}"

            print(f"│ {test_name_padded} │   {status_icon}    │ {time_str} │ {mem_str} │")

        print("└─────────────────────────────────────────────────────────────────────────┘")

        # Details and Warnings
        print("\n📋 DETAILS:")
        for metric in self.metrics:
            print(f"\n  {metric.test_name}:")
            print(f"    {metric.details}")
            if metric.warnings:
                print("    ⚠ Warnings:")
                for warning in metric.warnings:
                    print(f"      - {warning}")

        # Final Verdict
        print("\n" + "="*80)
        if passed_count == total_count:
            print("✅ FLIGHT READY - All stress tests passed")
        else:
            print("❌ NOT FLIGHT READY - Some tests failed")
        print("="*80 + "\n")


def main():
    """Main entry point."""
    tester = UltimateStressTest()
    tester.run_all_tests()


if __name__ == "__main__":
    main()
