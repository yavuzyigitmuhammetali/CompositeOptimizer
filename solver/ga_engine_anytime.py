"""
Anytime Genetic Algorithm Engine - Phase 2 Architecture
========================================================

Mission-Critical Threaded Optimization for Boeing/TUSAŞ Composite Design

This module implements the "Anytime" evolutionary algorithm that runs infinitely
until the user stops it, providing real-time feedback to the GUI.

Key Features:
-------------
1. **Infinite Loop**: Runs until stop_event is set
2. **Threading**: Non-blocking background execution
3. **Real-Time Feedback**: Emits best solution via queue/callback
4. **Cataclysmic Mutation**: Escapes local optima when stagnant
5. **Genomic Masking**: User-locked plies are MATHEMATICALLY immutable
6. **Weakest Link Fitness**: Perfect alignment with audit_engine.py

Author: Senior Aerospace Software Engineer
Verification: fitness 1.0 ⟺ audit_score 100
"""

import numpy as np
import random
import threading
import time
from typing import List, Dict, Optional, Callable
from queue import Queue
from dataclasses import dataclass
from copy import deepcopy

from core.rules import RuleConfig
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45
from solver.construct import StackBuilder
from solver.repair import (
    repair_contiguity_lamarckian,
    repair_damtol_lamarckian,
    repair_disorientation_lamarckian
)
from solver.fitness import (
    calculate_composite_fitness,
    calculate_weakest_panel_fitness
)


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class OptimizationStatus:
    """
    Real-time status update emitted to GUI.
    """
    generation: int
    best_fitness: float
    best_solution: np.ndarray
    elapsed_time: float
    stagnation_count: int
    is_running: bool


@dataclass
class OptimizationResult:
    """
    Final result returned when optimization stops.
    """
    best_solution: np.ndarray
    best_fitness: float
    total_generations: int
    total_time: float
    termination_reason: str  # "user_stop", "target_reached", "max_time"


# =============================================================================
# ANYTIME GENETIC OPTIMIZER
# =============================================================================

class AnytimeGeneticOptimizer:
    """
    Threaded "Anytime" Genetic Algorithm for Composite Optimization.

    Architecture:
    ------------
    - Runs in background thread
    - Infinite evolution loop until stopped
    - Emits progress updates via callback or queue
    - Implements cataclysmic mutation for anti-stagnation
    - Respects genomic masks (user-locked plies)
    - Uses Weakest Link fitness for audit alignment

    Usage:
    ------
    >>> optimizer = AnytimeGeneticOptimizer(
    ...     target_counts={0: 10, 90: 10, 45: 10, -45: 10},
    ...     config=RuleConfig(),
    ...     fixed_genes=None
    ... )
    >>> optimizer.start()
    >>> # ... wait for optimization ...
    >>> result = optimizer.stop()
    """

    def __init__(
        self,
        target_counts: Dict[int, int],
        config: RuleConfig,
        pop_size: int = 100,
        mutation_rate: float = 0.1,
        fixed_genes: Optional[np.ndarray] = None,
        panel_masks: Optional[np.ndarray] = None,
        progress_callback: Optional[Callable[[OptimizationStatus], None]] = None,
        stagnation_threshold: int = 50,
        cataclysm_intensity: float = 0.5
    ):
        """
        Initialize the Anytime optimizer.

        Args:
            target_counts: Target ply counts {0: n, 90: n, 45: n, -45: n}
            config: Rule configuration
            pop_size: Population size
            mutation_rate: Mutation probability
            fixed_genes: Genomic mask (None = all free, -1 = free, 0-3 = locked)
            panel_masks: 2D array of drop masks for weakest link evaluation
            progress_callback: Function to call with status updates
            stagnation_threshold: Generations without improvement before cataclysm
            cataclysm_intensity: Fraction of population to replace (0.0-1.0)
        """
        self.target_counts = target_counts
        self.config = config
        self.pop_size = pop_size
        self.mutation_rate = mutation_rate
        self.fixed_genes = fixed_genes
        self.panel_masks = panel_masks
        self.progress_callback = progress_callback
        self.stagnation_threshold = stagnation_threshold
        self.cataclysm_intensity = cataclysm_intensity

        # VMD Integration
        self.has_constraints = fixed_genes is not None
        self.has_panel_checks = panel_masks is not None and len(panel_masks) > 0

        # Precompute mutable indices for fast mutation
        if self.has_constraints:
            self.mutable_indices = np.where(fixed_genes == -1)[0]
        else:
            self.mutable_indices = None

        # Threading components
        self.stop_event = threading.Event()
        self.thread: Optional[threading.Thread] = None

        # Population state
        self.population: List[np.ndarray] = []
        self.best_solution: Optional[np.ndarray] = None
        self.best_fitness: float = 0.0
        self.generation: int = 0
        self.stagnation_count: int = 0
        self.start_time: float = 0.0

        # Extract target counts as separate values for Numba compatibility
        self.target_0 = int(target_counts.get(0, 0))
        self.target_90 = int(target_counts.get(90, 0))
        self.target_45 = int(target_counts.get(45, 0))
        self.target_m45 = int(target_counts.get(-45, 0))

    # =========================================================================
    # PUBLIC API
    # =========================================================================

    def start(self):
        """
        Start the optimization in a background thread.

        Non-blocking: Returns immediately while optimization runs.
        """
        if self.thread is not None and self.thread.is_alive():
            raise RuntimeError("Optimizer is already running")

        self.stop_event.clear()
        self.start_time = time.time()
        self.generation = 0
        self.stagnation_count = 0

        # Initialize population
        self._initialize_population()

        # Start background thread
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()

    def stop(self, timeout: float = 5.0) -> OptimizationResult:
        """
        Stop the optimization and wait for completion.

        Args:
            timeout: Maximum seconds to wait for thread to finish

        Returns:
            Final optimization result
        """
        self.stop_event.set()

        if self.thread is not None:
            self.thread.join(timeout=timeout)

        elapsed_time = time.time() - self.start_time

        return OptimizationResult(
            best_solution=self.best_solution.copy() if self.best_solution is not None else None,
            best_fitness=self.best_fitness,
            total_generations=self.generation,
            total_time=elapsed_time,
            termination_reason="user_stop"
        )

    def get_status(self) -> OptimizationStatus:
        """
        Get current optimization status (thread-safe).

        Returns:
            Current status snapshot
        """
        elapsed_time = time.time() - self.start_time
        is_running = self.thread is not None and self.thread.is_alive()

        return OptimizationStatus(
            generation=self.generation,
            best_fitness=self.best_fitness,
            best_solution=self.best_solution.copy() if self.best_solution is not None else None,
            elapsed_time=elapsed_time,
            stagnation_count=self.stagnation_count,
            is_running=is_running
        )

    # =========================================================================
    # CORE EVOLUTION LOOP
    # =========================================================================

    def _run_loop(self):
        """
        The infinite evolution loop (runs in background thread).

        Loop Structure:
        1. Evaluate population
        2. Check for improvement
        3. Selection
        4. Crossover & Mutation
        5. Repair & Restore Locks
        6. Check stagnation (trigger cataclysm if needed)
        7. Emit progress update
        8. Check stop event
        """
        while not self.stop_event.is_set():
            self.generation += 1

            # Step 1: Evaluate fitness for all individuals
            fitness_scores = [self._calculate_fitness(ind) for ind in self.population]

            # Step 2: Track best solution
            max_fitness = max(fitness_scores)
            max_idx = fitness_scores.index(max_fitness)

            improved = False
            if max_fitness > self.best_fitness:
                self.best_fitness = max_fitness
                self.best_solution = self.population[max_idx].copy()
                self.stagnation_count = 0
                improved = True
            else:
                self.stagnation_count += 1

            # Step 3: Check for stagnation and trigger cataclysm
            if self.stagnation_count >= self.stagnation_threshold:
                self._trigger_cataclysm()
                self.stagnation_count = 0

            # Step 4: Selection (Elitism: keep best 2)
            sorted_indices = sorted(range(len(fitness_scores)),
                                   key=lambda i: fitness_scores[i],
                                   reverse=True)
            new_pop = [self.population[sorted_indices[0]].copy(),
                      self.population[sorted_indices[1]].copy()]

            # Step 5: Crossover & Mutation
            while len(new_pop) < self.pop_size:
                parent1 = self._tournament_select(fitness_scores)
                parent2 = self._tournament_select(fitness_scores)

                child = self._crossover_gene_rank(parent1, parent2)
                child = self._mutate(child)

                # CRITICAL: Restore locks after genetic operators
                if self.has_constraints:
                    child = self._restore_locks(child)

                # Step 6: Lamarckian Repair
                if self.config.max_contiguity > 0:
                    child = repair_contiguity_lamarckian(child, self.config.max_contiguity)
                if self.config.damtol_rule:
                    child = repair_damtol_lamarckian(child)
                if self.config.disorientation_rule:
                    child = repair_disorientation_lamarckian(child)

                # CRITICAL: Restore locks AGAIN after repair
                if self.has_constraints:
                    child = self._restore_locks(child)

                new_pop.append(child)

            self.population = new_pop

            # Step 7: Emit progress update
            if improved or self.generation % 10 == 0:
                self._emit_progress()

            # Step 8: Small sleep to prevent CPU thrashing
            time.sleep(0.001)  # 1ms sleep

    # =========================================================================
    # INITIALIZATION
    # =========================================================================

    def _initialize_population(self):
        """
        Generate initial population using smart seeds.
        """
        self.population = []
        for _ in range(self.pop_size):
            if self.has_constraints:
                # VMD MODE: Constrained seeding
                ind = StackBuilder.generate_constrained_seed(
                    self.target_counts,
                    self.fixed_genes,
                    symmetry_enforced=self.config.symmetry_enforced
                )
            else:
                # STANDARD MODE: Unconstrained seeding
                ind = StackBuilder.generate_smart_seed(
                    self.target_counts,
                    symmetry_enforced=self.config.symmetry_enforced
                )

            # Apply repairs
            if self.config.max_contiguity > 0:
                ind = repair_contiguity_lamarckian(ind, self.config.max_contiguity)
            if self.config.damtol_rule:
                ind = repair_damtol_lamarckian(ind)
            if self.config.disorientation_rule:
                ind = repair_disorientation_lamarckian(ind)

            # Restore locks
            if self.has_constraints:
                ind = self._restore_locks(ind)

            self.population.append(ind)

    # =========================================================================
    # FITNESS EVALUATION
    # =========================================================================

    def _calculate_fitness(self, stack: np.ndarray) -> float:
        """
        Calculate fitness using Weakest Link function.

        This delegates to the Numba-optimized fitness module.
        """
        if self.has_panel_checks:
            # Weakest link across all panels
            fitness = calculate_weakest_panel_fitness(
                stack,
                self.panel_masks,
                np.int8(self.config.max_contiguity),
                np.float64(self.config.min_percentage),
                np.int8(2),  # grouping_proximity
                self.config.symmetry_enforced,
                self.config.damtol_rule,
                self.config.disorientation_rule
            )
        else:
            # Single laminate fitness
            fitness = calculate_composite_fitness(
                stack,
                np.int8(self.target_0),
                np.int8(self.target_90),
                np.int8(self.target_45),
                np.int8(self.target_m45),
                np.int8(self.config.max_contiguity),
                np.float64(self.config.min_percentage),
                np.int8(2),  # grouping_proximity
                self.config.symmetry_enforced,
                self.config.damtol_rule,
                self.config.disorientation_rule
            )

        return float(fitness)

    # =========================================================================
    # GENETIC OPERATORS
    # =========================================================================

    def _tournament_select(self, fitness_scores: List[float], k: int = 3) -> np.ndarray:
        """
        Tournament selection.
        """
        indices = random.sample(range(self.pop_size), k)
        best_idx = max(indices, key=lambda i: fitness_scores[i])
        return self.population[best_idx].copy()

    def _crossover_gene_rank(self, p1: np.ndarray, p2: np.ndarray) -> np.ndarray:
        """
        Gene-Rank Crossover (respects symmetry).
        """
        n = len(p1)

        if self.config.symmetry_enforced:
            # Symmetric mode
            half = n // 2
            cut = half // 2

            child_half = np.concatenate((p1[:cut], p2[cut:half]))

            from core.dna import get_symmetry_mirror
            return get_symmetry_mirror(child_half)
        else:
            # Non-symmetric mode
            cut_point = n // 2
            child = np.concatenate((p1[:cut_point], p2[cut_point:]))
            return child

    def _mutate(self, stack: np.ndarray) -> np.ndarray:
        """
        Swap mutation (respects symmetry and locks).
        """
        if random.random() < self.mutation_rate:
            if self.has_constraints:
                # Constrained mode: only mutate FREE genes
                if len(self.mutable_indices) < 2:
                    return stack

                idx1, idx2 = random.sample(list(self.mutable_indices), 2)
                stack[idx1], stack[idx2] = stack[idx2], stack[idx1]

                if self.config.symmetry_enforced:
                    n = len(stack)
                    mirror_idx1 = n - 1 - idx1
                    mirror_idx2 = n - 1 - idx2

                    if self.fixed_genes[mirror_idx1] == -1:
                        stack[mirror_idx1] = stack[idx1]
                    if self.fixed_genes[mirror_idx2] == -1:
                        stack[mirror_idx2] = stack[idx2]

            elif self.config.symmetry_enforced:
                # Symmetric mode (no constraints)
                n = len(stack) // 2
                idx1, idx2 = random.sample(range(n), 2)
                stack[idx1], stack[idx2] = stack[idx2], stack[idx1]
                stack[-1-idx1] = stack[idx1]
                stack[-1-idx2] = stack[idx2]

            else:
                # Non-symmetric mode (no constraints)
                n = len(stack)
                idx1, idx2 = random.sample(range(n), 2)
                stack[idx1], stack[idx2] = stack[idx2], stack[idx1]

        return stack

    def _restore_locks(self, stack: np.ndarray) -> np.ndarray:
        """
        Restore all locked genes (CRITICAL for VMD).
        """
        if not self.has_constraints:
            return stack

        for idx, lock_val in enumerate(self.fixed_genes):
            if lock_val != -1:
                stack[idx] = lock_val

        return stack

    # =========================================================================
    # CATACLYSMIC MUTATION
    # =========================================================================

    def _trigger_cataclysm(self):
        """
        Trigger cataclysmic mutation to escape local optima.

        Strategy:
        1. Keep best solution (elite)
        2. Replace bottom X% of population with random seeds
        3. This creates diversity while preserving good solutions
        """
        # Keep elite (best solution) if available
        elite = self.best_solution.copy() if self.best_solution is not None else self.population[0].copy()

        # Calculate how many to replace
        num_to_replace = int(self.pop_size * self.cataclysm_intensity)

        # Generate new random individuals
        new_individuals = []
        for _ in range(num_to_replace):
            if self.has_constraints:
                ind = StackBuilder.generate_constrained_seed(
                    self.target_counts,
                    self.fixed_genes,
                    symmetry_enforced=self.config.symmetry_enforced
                )
            else:
                ind = StackBuilder.generate_smart_seed(
                    self.target_counts,
                    symmetry_enforced=self.config.symmetry_enforced
                )

            # Apply repairs
            if self.config.max_contiguity > 0:
                ind = repair_contiguity_lamarckian(ind, self.config.max_contiguity)
            if self.config.damtol_rule:
                ind = repair_damtol_lamarckian(ind)
            if self.config.disorientation_rule:
                ind = repair_disorientation_lamarckian(ind)

            # Restore locks
            if self.has_constraints:
                ind = self._restore_locks(ind)

            new_individuals.append(ind)

        # Replace worst individuals
        self.population[:num_to_replace] = new_individuals

        # Ensure elite survives
        self.population[0] = elite

    # =========================================================================
    # PROGRESS REPORTING
    # =========================================================================

    def _emit_progress(self):
        """
        Emit progress update via callback.
        """
        if self.progress_callback is not None:
            status = self.get_status()
            try:
                self.progress_callback(status)
            except Exception as e:
                # Don't crash optimization if callback fails
                print(f"Progress callback error: {e}")
