"""
Genetic Algorithm Engine - Phase 9.6 Update.
Now respects all rule flags including disorientation_rule.
"""
import numpy as np
import random
from typing import List, Dict, Optional
from copy import deepcopy
from core.rules import RuleConfig
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45, check_contiguity_fast, count_disorientation_violations
from solver.construct import StackBuilder
from solver.repair import (
    repair_contiguity_lamarckian,
    repair_damtol_lamarckian,
    repair_disorientation_lamarckian
)


class GeneticOptimizer:
    """
    Genetic Algorithm for Laminate Optimization.

    Phase 9.5 Critical Fix:
    - Respects symmetry_enforced flag in:
      * Population initialization
      * Crossover operations
      * Mutation operations

    Phase 9.6 Update:
    - Added disorientation_rule support

    Phase 9.7 Update (Critical Bug Fix):
    - Added panel_masks for "Weakest Link Fitness"
    - Fitness now checks master AND all derived panels for constraint violations
    """

    def __init__(
        self,
        target_counts: Dict[int, int],
        config: RuleConfig,
        pop_size=100,
        mutation_rate=0.1,
        fixed_genes: Optional[np.ndarray] = None,
        panel_masks: Optional[List[np.ndarray]] = None
    ):
        self.target_counts = target_counts
        self.config = config
        self.pop_size = pop_size
        self.mutation_rate = mutation_rate
        self.population: List[np.ndarray] = []

        # VMD Integration: Lock constraints (Phase 10)
        self.fixed_genes = fixed_genes  # 1D array: 0-3 = locked, -1 = free
        self.has_constraints = fixed_genes is not None

        # Phase 9.7: Panel Masks for Weakest Link Fitness (CRITICAL!)
        # Each mask is a boolean array indicating which plies survive after dropping
        self.panel_masks = panel_masks  # List[np.ndarray[bool]]
        self.has_panel_checks = panel_masks is not None and len(panel_masks) > 0

        # Precompute mutable indices for fast mutation
        if self.has_constraints:
            self.mutable_indices = np.where(fixed_genes == -1)[0]
        else:
            self.mutable_indices = None

        # Calculate target ratios for fitness
        total = sum(target_counts.values())
        self.target_ratios = {k: v / total for k, v in target_counts.items()}

    def initialize_population(self):
        """
        Generates initial population using Smart Seeds.

        Phase 9.5 Fix: Passes symmetry_enforced flag to StackBuilder!
        Phase 9.6 Update: Applies disorientation repair if enabled.
        Phase 10 Update: Uses constrained seeding when fixed_genes is present.
        """
        self.population = []
        for _ in range(self.pop_size):
            if self.has_constraints:
                # VMD MODE: Use constrained seeding
                ind = StackBuilder.generate_constrained_seed(
                    self.target_counts,
                    self.fixed_genes,
                    symmetry_enforced=self.config.symmetry_enforced
                )
            else:
                # STANDARD MODE: Use unconstrained seeding
                ind = StackBuilder.generate_smart_seed(
                    self.target_counts,
                    symmetry_enforced=self.config.symmetry_enforced
                )

            # Apply repairs to ensure constraints are met from start
            if self.config.max_contiguity > 0:
                ind = repair_contiguity_lamarckian(ind, self.config.max_contiguity)
            if self.config.damtol_rule:
                ind = repair_damtol_lamarckian(ind)
            if self.config.disorientation_rule:
                ind = repair_disorientation_lamarckian(ind)

            # CRITICAL: Restore locks after repair (repair might have mutated them)
            if self.has_constraints:
                ind = self._restore_locks(ind)

            self.population.append(ind)

    def calculate_fitness(self, stack: np.ndarray) -> float:
        """
        Fitness = 1.0 / (1.0 + Error).
        Error = Deviation from target counts + Soft Constraint Penalties.

        Phase 9.7 Critical Fix: "Weakest Link Fitness"
        - Now checks master laminate AND all derived panels
        - If any panel violates contiguity/disorientation, applies severe penalty
        - Prevents GA from producing "perfect" master that creates bad derived panels
        """
        error = 0.0
        n = len(stack)

        # 1. Target Count Deviation (Objective)
        # Count current distribution
        counts = {PLY_0: 0, PLY_90: 0, PLY_45: 0, PLY_M45: 0}
        for val in stack:
            counts[val] += 1

        # Calculate deviation from desired counts
        for angle_code, target_count in {PLY_0: self.target_counts.get(0,0),
                                       PLY_90: self.target_counts.get(90,0),
                                       PLY_45: self.target_counts.get(45,0),
                                       PLY_M45: self.target_counts.get(-45,0)}.items():
            current = counts.get(angle_code, 0)
            # Weighted error: Missing a ply is bad.
            error += abs(current - target_count) * 10.0

        # Calculate base fitness
        base_fitness = 1.0 / (1.0 + error)

        # 2. CRITICAL: Weakest Link Check (Phase 9.7)
        # If master is not perfect, no need to check panels (optimization)
        if base_fitness < 0.99:
            return base_fitness

        # Master is good! Now check all derived panels for constraint violations
        if self.has_panel_checks:
            for panel_idx, mask in enumerate(self.panel_masks):
                # Simulate the panel by applying the drop mask
                panel_stack = stack[mask]

                # Skip empty panels
                if len(panel_stack) == 0:
                    continue

                # Check Contiguity Rule (CRITICAL: This is where violations occur!)
                if self.config.max_contiguity > 0:
                    if not check_contiguity_fast(panel_stack, self.config.max_contiguity):
                        # SEVERE PENALTY: This solution creates contiguity violations in thinner panels!
                        # Return very low fitness to discourage this solution
                        return 0.1  # Heavy penalty! (was 1.0, now dangerous)

                # Check Disorientation Rule
                if self.config.disorientation_rule:
                    violations = count_disorientation_violations(panel_stack)
                    if violations > 0:
                        # Penalty for disorientation violations
                        return 0.3  # Moderate penalty (disorientation is less critical than contiguity)

        # All panels passed! This is a truly valid solution.
        return base_fitness

    def evolve(self, generations=50):
        """
        Runs the GA loop.

        Phase 9.6 Update: Applies disorientation repair conditionally.
        """
        for gen in range(generations):
            # 1. Evaluate
            fitness_scores = [self.calculate_fitness(ind) for ind in self.population]

            # 2. Select (Elitism: Keep best 2)
            sorted_pop = [x for _, x in sorted(zip(fitness_scores, self.population), key=lambda pair: pair[0], reverse=True)]
            new_pop = sorted_pop[:2]

            # 3. Crossover & Mutation
            while len(new_pop) < self.pop_size:
                parent1 = self._tournament_select(fitness_scores)
                parent2 = self._tournament_select(fitness_scores)

                child = self._crossover_gene_rank(parent1, parent2)
                child = self._mutate(child)

                # VMD: Restore locks after crossover/mutation (CRITICAL!)
                if self.has_constraints:
                    child = self._restore_locks(child)

                # 4. Lamarckian Repair (CRITICAL)
                if self.config.max_contiguity > 0:
                    child = repair_contiguity_lamarckian(child, self.config.max_contiguity)
                if self.config.damtol_rule:
                    child = repair_damtol_lamarckian(child)
                if self.config.disorientation_rule:
                    child = repair_disorientation_lamarckian(child)

                # VMD: Restore locks AGAIN after repair (repair might mutate locks)
                if self.has_constraints:
                    child = self._restore_locks(child)

                new_pop.append(child)

            self.population = new_pop

            # Print progress every 10 gens
            if gen % 10 == 0:
                best_fit = fitness_scores[0] # Since we sorted for elitism calculation, but loop continues
                # Re-evaluate best of current gen
                current_best_fit = max([self.calculate_fitness(ind) for ind in self.population])
                print(f"Gen {gen}: Best Fitness = {current_best_fit:.4f}")

        return sorted_pop[0] # Return best

    def _tournament_select(self, fitness_scores, k=3):
        indices = random.sample(range(self.pop_size), k)
        best_idx = max(indices, key=lambda i: fitness_scores[i])
        return self.population[best_idx]

    def _crossover_gene_rank(self, p1, p2):
        """
        Gene-Rank Crossover: Keeps outer plies (High Importance) from Parent 1,
        inner plies from Parent 2.

        Phase 9.5 Fix: Respects symmetry_enforced flag!
        """
        n = len(p1)

        if self.config.symmetry_enforced:
            # SYMMETRIC MODE: Work on half-stack and mirror
            half = n // 2
            cut = half // 2  # Split half-stack

            # Construct Child Half
            # Outer part from P1, Inner part from P2
            child_half = np.concatenate((p1[:cut], p2[cut:half]))

            # Mirror to Full
            from core.dna import get_symmetry_mirror
            return get_symmetry_mirror(child_half)

        else:
            # NON-SYMMETRIC MODE: Work on full stack
            # Single-point crossover in full stack
            cut_point = n // 2

            # Create child by combining parts
            child = np.concatenate((p1[:cut_point], p2[cut_point:]))
            return child

    def _mutate(self, stack):
        """
        Swaps two random plies.

        Phase 9.5 Fix: Respects symmetry_enforced flag!
        Phase 10 Update: Respects fixed_genes constraints!
        """
        if random.random() < self.mutation_rate:
            if self.has_constraints:
                # CONSTRAINED MODE: Only mutate FREE genes (CRITICAL!)
                if len(self.mutable_indices) < 2:
                    # Not enough FREE genes to swap
                    return stack

                # Pick two random FREE indices
                idx1, idx2 = random.sample(list(self.mutable_indices), 2)

                # Swap (only FREE genes can be swapped)
                stack[idx1], stack[idx2] = stack[idx2], stack[idx1]

                # If symmetry is enforced, update mirrors (if they're also FREE)
                if self.config.symmetry_enforced:
                    n = len(stack)
                    mirror_idx1 = n - 1 - idx1
                    mirror_idx2 = n - 1 - idx2

                    # Only update mirrors if they're also FREE
                    if self.fixed_genes[mirror_idx1] == -1:
                        stack[mirror_idx1] = stack[idx1]
                    if self.fixed_genes[mirror_idx2] == -1:
                        stack[mirror_idx2] = stack[idx2]

            elif self.config.symmetry_enforced:
                # SYMMETRIC MODE (no constraints): Mutate half-stack and update mirror
                n = len(stack) // 2
                idx1, idx2 = random.sample(range(n), 2)

                # Swap in half-stack
                stack[idx1], stack[idx2] = stack[idx2], stack[idx1]

                # Update mirror (Symmetry)
                stack[-1-idx1] = stack[idx1]
                stack[-1-idx2] = stack[idx2]

            else:
                # NON-SYMMETRIC MODE (no constraints): Mutate anywhere in full stack
                n = len(stack)
                idx1, idx2 = random.sample(range(n), 2)

                # Simple swap
                stack[idx1], stack[idx2] = stack[idx2], stack[idx1]

        return stack

    def _restore_locks(self, stack: np.ndarray) -> np.ndarray:
        """
        Restore all locked genes to their fixed values.

        This is CRITICAL for VMD integration. After crossover, mutation, or repair,
        we MUST restore the user's locks to ensure they are never modified.

        Args:
            stack: DNA array (potentially modified)

        Returns:
            np.ndarray: DNA array with all locks restored

        Time Complexity: O(n) where n = len(stack)

        Example:
            >>> fixed_genes = np.array([0, 0, -1, -1, 1, 1], dtype=np.int8)
            >>> stack = np.array([2, 3, 1, 0, 2, 3], dtype=np.int8)  # Corrupted
            >>> restored = _restore_locks(stack)
            >>> print(restored)
            [0, 0, 1, 0, 1, 1]  # Rows 0,1,4,5 restored from fixed_genes
            #   ^--locked--^    ^-FREE-^  ^--locked--^
        """
        if not self.has_constraints:
            return stack

        # Overwrite locked positions with original values
        for idx, lock_val in enumerate(self.fixed_genes):
            if lock_val != -1:
                # This is a locked gene - restore it
                stack[idx] = lock_val

        return stack
