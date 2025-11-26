#!/usr/bin/env python3
"""
URGENT DIAGNOSTIC - Performance Profiling & Logic Verification

Tests the HybridAnytimeGeneticOptimizer under the user's reported scenario:
- 3 panels with different ply counts
- Critical constraint: Panel 2 needs 6x 0°
- Measures timing, fitness components, and mutation effectiveness

Goal: Identify why fitness is stuck at 0.0 and execution is slow.
"""

import numpy as np
import time
from typing import Dict, List, Tuple
from core.matrix_model import MasterSequence, SolverConfiguration
from core.rules import RuleConfig
from solver.ga_engine import HybridAnytimeGeneticOptimizer
from solver.fitness_vectorized import build_target_tensor


class TimingStats:
    """Track timing for different operations."""
    def __init__(self):
        self.fitness_times: List[float] = []
        self.mutation_times: List[float] = []
        self.generation_times: List[float] = []
        self.smart_mutation_triggers = 0
        self.smart_mutation_successes = 0

    def report(self):
        """Print timing report."""
        print("\n" + "="*60)
        print("TIMING ANALYSIS")
        print("="*60)
        if self.fitness_times:
            print(f"Fitness evaluation: {np.mean(self.fitness_times)*1000:.2f}ms avg, "
                  f"{np.sum(self.fitness_times):.2f}s total")
        if self.mutation_times:
            print(f"Mutation: {np.mean(self.mutation_times)*1000:.2f}ms avg, "
                  f"{np.sum(self.mutation_times):.2f}s total")
        if self.generation_times:
            print(f"Per generation: {np.mean(self.generation_times):.2f}s avg, "
                  f"{np.sum(self.generation_times):.2f}s total")
        print(f"Smart mutation triggers: {self.smart_mutation_triggers}")
        print(f"Smart mutation successes: {self.smart_mutation_successes}")
        print(f"Success rate: {100*self.smart_mutation_successes/(self.smart_mutation_triggers+1e-9):.1f}%")


def setup_user_scenario() -> Tuple[MasterSequence, Dict[int, int], np.ndarray, RuleConfig]:
    """
    Setup the exact scenario reported by user:
    - Panel 0: 40 plies
    - Panel 1: 38 plies
    - Panel 2: 36 plies
    - Critical constraint: Panel 2 needs 6x 0°
    """
    print("="*60)
    print("SETUP: User's Scenario")
    print("="*60)

    # Master sequence (40 plies)
    master = MasterSequence.empty(max_plies=40, default_angle=0)
    print(f"✓ Master sequence: {master.max_plies} plies")

    # Panel ply counts
    panel_ply_counts = {0: 40, 1: 38, 2: 36}
    print(f"✓ Panel counts: {panel_ply_counts}")

    # Target counts per panel
    # Panel 0 (40 plies): 8x +45°, 8x -45°, rest distributed
    # Panel 1 (38 plies): Similar proportional
    # Panel 2 (36 plies): CRITICAL - needs 6x 0°
    target_tensor = np.array([
        [12, 12, 8, 8],   # Panel 0: balanced
        [12, 11, 8, 7],   # Panel 1: slightly tapered
        [6, 11, 10, 9],   # Panel 2: CRITICAL - 6x 0°
    ], dtype=np.int64)

    print(f"✓ Target tensor shape: {target_tensor.shape}")
    print(f"  Panel 0 targets: {target_tensor[0]} (total: {target_tensor[0].sum()})")
    print(f"  Panel 1 targets: {target_tensor[1]} (total: {target_tensor[1].sum()})")
    print(f"  Panel 2 targets: {target_tensor[2]} (total: {target_tensor[2].sum()}) ⚠️ CRITICAL")

    # Rules
    config = RuleConfig(
        symmetry_enforced=False,
        balance_enforced=True,
        ten_percent_rule=True,
        max_contiguity=4,
        disorientation_rule=True
    )
    print(f"✓ Rules: Balance={config.balance_enforced}, 10%={config.ten_percent_rule}, "
          f"Contiguity={config.max_contiguity}, Disorientation={config.disorientation_rule}")

    return master, panel_ply_counts, target_tensor, config


def analyze_fitness_components(optimizer: HybridAnytimeGeneticOptimizer, gen: int):
    """Analyze fitness components of best solution."""
    if optimizer.best is None:
        print(f"Gen {gen}: No best solution yet")
        return

    # Get fitness tuple
    best_fit_tuple = optimizer.best_fitness  # (-hard, -soft)
    hard_penalty = -best_fit_tuple[0]
    soft_penalty = -best_fit_tuple[1]

    # Get fitness details
    if hasattr(optimizer.best, '_fitness_details'):
        details = optimizer.best._fitness_details

        print(f"\nGen {gen} FITNESS BREAKDOWN:")
        print(f"  Best fitness tuple: {best_fit_tuple}")
        print(f"  Hard penalty: {hard_penalty:.2f}")
        print(f"  Soft penalty: {soft_penalty:.2f}")
        print(f"  Components:")
        print(f"    - Target count penalty: {details.get('target_count_penalty', [0])[0]:.2f}")
        print(f"    - Balance penalty: {details.get('balance_penalty', [0])[0]:.2f}")
        print(f"    - Symmetry penalty: {details.get('symmetry_penalty', 0):.2f}")
        print(f"    - Contiguity overage: {details.get('contiguity_overage', [0])[0]:.2f}")
        print(f"    - Disorientation violations: {details.get('disorientation_violations', [0])[0]:.2f}")
        print(f"    - Grouping penalty: {details.get('grouping_penalty', [0])[0]:.2f}")
        print(f"    - Staggering penalty: {details.get('staggering_penalty', [0])[0]:.2f}")


def analyze_topology_violations(optimizer: HybridAnytimeGeneticOptimizer, gen: int):
    """Analyze topology violations in detail."""
    stats = optimizer.get_topology_stats()

    if not stats:
        return

    print(f"\n  Topology Analysis:")
    print(f"    Panel angles:")
    for panel_idx, angles in stats['panel_angles'].items():
        total = sum(angles.values())
        print(f"      Panel {panel_idx} ({total} plies): {angles}")

    violations = stats.get('panel_violations', [])
    if violations:
        print(f"    ⚠️  VIOLATIONS ({len(violations)}):")
        for v in violations[:5]:  # Show first 5
            print(f"      - Panel {v['panel']}, {v['angle']}°: {v['actual']} "
                  f"(target: {v['target']}, deficit: {v['deficit']})")
        if len(violations) > 5:
            print(f"      ... and {len(violations) - 5} more")
    else:
        print(f"    ✓ NO VIOLATIONS - Perfect solution!")


def instrument_optimizer(optimizer: HybridAnytimeGeneticOptimizer, timing: TimingStats):
    """Monkey-patch optimizer to track timing and effectiveness."""

    # Original methods
    original_calculate_fitness = optimizer._calculate_fitness
    original_smart_mutate = optimizer._smart_mutate

    def tracked_calculate_fitness(genome):
        start = time.time()
        result = original_calculate_fitness(genome)
        timing.fitness_times.append(time.time() - start)
        return result

    def tracked_smart_mutate(genome, allow_priority):
        start = time.time()

        # Check violations before
        violations_before = None
        if optimizer.panel_target_counts is not None:
            info = optimizer._identify_violations(genome)
            violations_before = info is not None
            if violations_before:
                timing.smart_mutation_triggers += 1

        # Apply mutation
        result = original_smart_mutate(genome, allow_priority)

        # Check violations after
        if violations_before:
            info_after = optimizer._identify_violations(result)
            violations_after = info_after is not None
            if violations_before and not violations_after:
                timing.smart_mutation_successes += 1

        timing.mutation_times.append(time.time() - start)
        return result

    # Replace methods
    optimizer._calculate_fitness = tracked_calculate_fitness
    optimizer._smart_mutate = tracked_smart_mutate


def profile_solver():
    """Main profiling function."""
    print("\n" + "="*60)
    print("URGENT DIAGNOSTIC - Performance Profiling")
    print("="*60 + "\n")

    # Setup
    master, panel_ply_counts, target_tensor, config = setup_user_scenario()

    # Create optimizer
    print("\n" + "="*60)
    print("CREATING OPTIMIZER")
    print("="*60)
    optimizer = HybridAnytimeGeneticOptimizer(
        master_sequence=master,
        panel_ply_counts=panel_ply_counts,
        config=config,
        panel_target_counts=target_tensor,
        pop_size=50,  # Small for profiling
        mutation_rate=0.1,
    )
    print(f"✓ Optimizer created (pop_size=50)")
    print(f"✓ Solver config: {optimizer.solver_config}")

    # Instrument for timing
    timing = TimingStats()
    instrument_optimizer(optimizer, timing)
    print(f"✓ Instrumentation enabled")

    # Run evolution with detailed logging
    print("\n" + "="*60)
    print("RUNNING EVOLUTION (10 Generations)")
    print("="*60)

    num_generations = 10

    for gen in range(num_generations):
        gen_start = time.time()

        # Run one generation manually to track progress
        if not optimizer.population:
            optimizer._initialize_population()

        allow_priority_mutation = gen >= optimizer.freeze_priority_generations

        # Evaluate
        fitness_scores = [optimizer._calculate_fitness(ind) for ind in optimizer.population]

        # Find best using max (handles tuples)
        best_score = max(fitness_scores)
        best_idx = fitness_scores.index(best_score)

        if best_score > optimizer.best_fitness:
            optimizer.best_fitness = best_score
            optimizer.best = optimizer.population[best_idx].copy()

        # Print status
        print(f"\n{'='*60}")
        print(f"GENERATION {gen}")
        print(f"{'='*60}")

        # Fitness analysis
        analyze_fitness_components(optimizer, gen)

        # Topology analysis
        analyze_topology_violations(optimizer, gen)

        # Evolve population
        new_pop = [optimizer.population[best_idx].copy()]

        while len(new_pop) < optimizer.pop_size:
            parent1 = optimizer._tournament_select(fitness_scores)
            parent2 = optimizer._tournament_select(fitness_scores)
            child = optimizer._crossover(parent1, parent2)
            child = optimizer._smart_mutate(child, allow_priority_mutation)
            new_pop.append(child)

        optimizer.population = new_pop

        gen_time = time.time() - gen_start
        timing.generation_times.append(gen_time)

        print(f"\n  Generation time: {gen_time:.2f}s")
        print(f"  Avg fitness eval: {np.mean(timing.fitness_times[-len(fitness_scores):])*1000:.2f}ms")

        # Check if stuck (tuple comparison)
        if gen > 3 and optimizer.best_fitness == (-float("inf"), -float("inf")):
            print("\n⚠️  WARNING: Fitness stuck at initial value for 3+ generations!")
            print("   Possible causes:")
            print("   1. Population initialization failed")
            print("   2. All solutions violate constraints equally")
            print("   3. Mutation failing to explore valid solutions")

    # Final report
    print("\n" + "="*60)
    print("FINAL RESULTS")
    print("="*60)
    best_fit_tuple = optimizer.best_fitness
    hard_penalty = -best_fit_tuple[0]
    soft_penalty = -best_fit_tuple[1]
    print(f"Best fitness tuple: {best_fit_tuple}")
    print(f"Hard penalty: {hard_penalty:.2f}")
    print(f"Soft penalty: {soft_penalty:.2f}")
    print(f"Final violations: {len(optimizer.get_topology_stats().get('panel_violations', []))}")

    timing.report()

    # Diagnose issues
    print("\n" + "="*60)
    print("DIAGNOSTIC SUMMARY")
    print("="*60)

    if hard_penalty > 100:
        print("🔴 ISSUE: Hard penalties are still high")
        print(f"   Hard penalty: {hard_penalty:.1f}")
        print("   Optimizer struggling to meet physical constraints")
    elif hard_penalty < 1.0:
        print("✅ GOOD: Hard penalties are low (physical constraints mostly met)")
        print(f"   Hard penalty: {hard_penalty:.2f}")

    if np.mean(timing.mutation_times) > 0.01:  # 10ms
        print(f"🔴 ISSUE CONFIRMED: Smart mutation is slow ({np.mean(timing.mutation_times)*1000:.1f}ms avg)")
        print("   Likely cause: Calling topology generation inside mutation loop")
        print("   Recommendation: Cache topology or reduce mutation frequency")

    if timing.smart_mutation_successes == 0:
        print("🔴 ISSUE CONFIRMED: Smart mutations never succeed")
        print("   Likely cause: Mutation logic not effectively fixing violations")
        print("   Recommendation: Review _identify_violations and _apply_smart_mutation")

    if np.mean(timing.generation_times) > 10.0:
        print(f"🔴 ISSUE CONFIRMED: Generations are very slow ({np.mean(timing.generation_times):.1f}s)")
        print("   At this rate, 100 generations would take ~17 minutes")

    # Check for specific penalty issues
    if optimizer.best and hasattr(optimizer.best, '_fitness_details'):
        details = optimizer.best._fitness_details
        target_penalty = details.get('target_count_penalty', [0])
        if isinstance(target_penalty, np.ndarray):
            target_penalty = target_penalty.max()

        if target_penalty > 10:
            print(f"🔴 ISSUE CONFIRMED: Target count penalty is high ({target_penalty:.1f})")
            print("   Optimizer is struggling to meet per-panel angle targets")
            print("   Recommendation: Check if targets are feasible given constraints")


def main():
    """Run profiling."""
    try:
        profile_solver()
        print("\n✅ Profiling complete!")
        return 0
    except Exception as e:
        print("\n❌ Profiling failed!")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
