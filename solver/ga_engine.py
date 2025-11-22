"""
Genetic Algorithm Engine - Phase 9.6 Update.
Now respects all rule flags including disorientation_rule.
"""
import numpy as np
import random
from typing import List, Dict
from copy import deepcopy
from core.rules import RuleConfig
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45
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
    """

    def __init__(self, target_counts: Dict[int, int], config: RuleConfig, pop_size=100, mutation_rate=0.1):
        self.target_counts = target_counts
        self.config = config
        self.pop_size = pop_size
        self.mutation_rate = mutation_rate
        self.population: List[np.ndarray] = []

        # Calculate target ratios for fitness
        total = sum(target_counts.values())
        self.target_ratios = {k: v / total for k, v in target_counts.items()}

    def initialize_population(self):
        """
        Generates initial population using Smart Seeds.

        Phase 9.5 Fix: Passes symmetry_enforced flag to StackBuilder!
        Phase 9.6 Update: Applies disorientation repair if enabled.
        """
        self.population = []
        for _ in range(self.pop_size):
            # CRITICAL FIX: Pass symmetry flag to StackBuilder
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

            self.population.append(ind)

    def calculate_fitness(self, stack: np.ndarray) -> float:
        """
        Fitness = 1.0 / (1.0 + Error).
        Error = Deviation from target counts + Soft Constraint Penalties.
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

        # 2. Soft Constraint Penalties (If repair failed or soft mode)
        # (Currently our repair is strong, so this might be 0)

        return 1.0 / (1.0 + error)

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

                # 4. Lamarckian Repair (CRITICAL)
                if self.config.max_contiguity > 0:
                    child = repair_contiguity_lamarckian(child, self.config.max_contiguity)
                if self.config.damtol_rule:
                    child = repair_damtol_lamarckian(child)
                if self.config.disorientation_rule:
                    child = repair_disorientation_lamarckian(child)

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
        """
        if random.random() < self.mutation_rate:
            if self.config.symmetry_enforced:
                # SYMMETRIC MODE: Mutate half-stack and update mirror
                n = len(stack) // 2
                idx1, idx2 = random.sample(range(n), 2)

                # Swap in half-stack
                stack[idx1], stack[idx2] = stack[idx2], stack[idx1]

                # Update mirror (Symmetry)
                stack[-1-idx1] = stack[idx1]
                stack[-1-idx2] = stack[idx2]

            else:
                # NON-SYMMETRIC MODE: Mutate anywhere in full stack
                n = len(stack)
                idx1, idx2 = random.sample(range(n), 2)

                # Simple swap
                stack[idx1], stack[idx2] = stack[idx2], stack[idx1]

        return stack
