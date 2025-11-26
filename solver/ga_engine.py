"""
Genetic Algorithm Engine - Phase 9.6 Update.
Now respects all rule flags including disorientation_rule.
"""
import numpy as np
import random
from dataclasses import dataclass
from typing import List, Dict, Optional
from core.rules import RuleConfig
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45, check_contiguity_fast, count_disorientation_violations
from core.matrix_model import MasterSequence, PriorityVector
from solver.construct import StackBuilder
from solver.fitness_vectorized import evaluate_vectorized
from solver.repair import (
    repair_contiguity_lamarckian,
    repair_damtol_lamarckian,
    repair_disorientation_lamarckian
)
from solver.topology import generate_topology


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


# ============================================================================
# MASTER PLY + PRIORITY VECTOR OPTIMIZER (HYBRID ANYTIME)
# ============================================================================

@dataclass
class DualChromosome:
    """Dual genome containing master angles and global priority vector."""
    master_angles: np.ndarray
    priority_values: np.ndarray

    def copy(self) -> "DualChromosome":
        return DualChromosome(self.master_angles.copy(), self.priority_values.copy())


class HybridAnytimeGeneticOptimizer:
    """
    Anytime evolutionary engine for the Master Ply architecture.

    Phase 1 (Stability): Priority vector is frozen; only angles mutate.
    Phase 2 (Exploration): Priority vector mutations are enabled to search
    for better drop orderings/topologies.
    """

    def __init__(
        self,
        master_sequence: MasterSequence,
        panel_ply_counts: Dict[int, int],
        config: RuleConfig,
        pop_size: int = 100,
        mutation_rate: float = 0.1,
        priority_mutation_rate: float = 0.05,
        freeze_priority_generations: int = 25,
        surface_priority: float = 1.0,
    ) -> None:
        self.master_template = master_sequence
        self.panel_ply_counts = panel_ply_counts
        self.config = config
        self.pop_size = pop_size
        self.mutation_rate = mutation_rate
        self.priority_mutation_rate = priority_mutation_rate
        self.freeze_priority_generations = freeze_priority_generations
        self.surface_priority = surface_priority

        self.priority_template = PriorityVector.center_out(
            master_sequence.max_plies,
            surface_priority=surface_priority
        )

        self.population: List[DualChromosome] = []
        self.best: Optional[DualChromosome] = None
        self.best_fitness: float = float("-inf")
        self.allowed_angles = np.array([0, 90, 45, -45], dtype=np.int8)

        self.priority_mutable_indices = (
            np.arange(1, master_sequence.max_plies - 1)
            if master_sequence.max_plies > 2 else np.array([], dtype=np.int64)
        )

        self._validate_user_locks()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def evolve(self, generations: int = 100) -> DualChromosome:
        """
        Run the hybrid anytime loop for a fixed number of generations.
        """
        if not self.population:
            self._initialize_population()

        for gen in range(generations):
            allow_priority_mutation = gen >= self.freeze_priority_generations

            fitness_scores = [self._calculate_fitness(ind) for ind in self.population]
            best_idx = int(np.argmax(fitness_scores))
            best_score = fitness_scores[best_idx]

            if best_score > self.best_fitness:
                self.best_fitness = best_score
                self.best = self.population[best_idx].copy()

            # Elitism: keep the current best
            new_pop = [self.population[best_idx].copy()]

            while len(new_pop) < self.pop_size:
                parent1 = self._tournament_select(fitness_scores)
                parent2 = self._tournament_select(fitness_scores)
                child = self._crossover(parent1, parent2)
                child = self._mutate(child, allow_priority_mutation)
                new_pop.append(child)

            self.population = new_pop

        return self.best

    # ------------------------------------------------------------------
    # Initialization
    # ------------------------------------------------------------------
    def _initialize_population(self) -> None:
        self.population = []
        for _ in range(self.pop_size):
            angles = self._seed_master_angles()
            priorities = self._seed_priority_vector()
            self.population.append(DualChromosome(angles, priorities))

    def _seed_master_angles(self) -> np.ndarray:
        angles = self.master_template.angles.copy()
        mutable = self.master_template.mutable_indices
        if len(mutable) > 0:
            random_angles = np.random.choice(self.allowed_angles, size=len(mutable))
            angles[mutable] = random_angles
        return angles

    def _seed_priority_vector(self) -> np.ndarray:
        base = self.priority_template.values.copy()
        noise = np.random.uniform(-0.05, 0.05, size=base.shape)
        priorities = np.clip(base + noise, 0.0, 1.0)
        self._enforce_surface_priority(priorities)
        return priorities

    # ------------------------------------------------------------------
    # Fitness
    # ------------------------------------------------------------------
    def _calculate_fitness(self, genome: DualChromosome) -> float:
        mask = generate_topology(genome.master_angles, genome.priority_values, self.panel_ply_counts)

        contig_limit = self.config.max_contiguity if self.config.max_contiguity > 0 else 10**6
        contig_weight = 0.0 if self.config.max_contiguity <= 0 else 5.0
        dis_limit = 45
        dis_weight = 1.0 if self.config.disorientation_rule else 0.0
        if not self.config.disorientation_rule:
            dis_limit = 10**6

        fitness, _ = evaluate_vectorized(
            mask,
            genome.master_angles,
            max_contiguity=contig_limit,
            disorientation_limit=dis_limit,
            contiguity_weight=contig_weight,
            disorientation_weight=dis_weight,
            aggregation="worst",
        )
        return float(fitness)

    # ------------------------------------------------------------------
    # Genetic operators
    # ------------------------------------------------------------------
    def _tournament_select(self, fitness_scores: List[float], k: int = 3) -> DualChromosome:
        indices = random.sample(range(len(self.population)), k)
        best_idx = max(indices, key=lambda i: fitness_scores[i])
        return self.population[best_idx].copy()

    def _crossover(self, p1: DualChromosome, p2: DualChromosome) -> DualChromosome:
        child_angles = self._crossover_master(p1.master_angles, p2.master_angles)
        child_priorities = self._crossover_priority(p1.priority_values, p2.priority_values)
        child = DualChromosome(child_angles, child_priorities)
        self._restore_locks(child.master_angles)
        self._enforce_surface_priority(child.priority_values)
        return child

    def _crossover_master(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        n = len(a)
        if self.config.symmetry_enforced:
            half = n // 2
            cut = half // 2
            child_half = np.concatenate((a[:cut], b[cut:half]))
            mirror = np.concatenate((child_half, child_half[::-1]))
            return mirror.astype(np.int8)

        cut = n // 2
        child = np.concatenate((a[:cut], b[cut:]))
        return child.astype(np.int8)

    def _crossover_priority(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        mask = np.random.rand(len(a)) < 0.5
        child = np.where(mask, a, b)
        return np.clip(child, 0.0, 1.0)

    def _mutate(self, genome: DualChromosome, allow_priority: bool) -> DualChromosome:
        if random.random() < self.mutation_rate and len(self.master_template.mutable_indices) > 0:
            idx = int(random.choice(self.master_template.mutable_indices))
            genome.master_angles[idx] = np.int8(random.choice(self.allowed_angles))

        if allow_priority and len(self.priority_mutable_indices) >= 2:
            if random.random() < self.priority_mutation_rate:
                i, j = random.sample(list(self.priority_mutable_indices), 2)
                genome.priority_values[i], genome.priority_values[j] = (
                    genome.priority_values[j],
                    genome.priority_values[i],
                )
                # Small jitter to explore non-trivial drop orderings
                genome.priority_values[i] = np.clip(
                    genome.priority_values[i] + np.random.uniform(-0.05, 0.05), 0.0, 1.0
                )
                genome.priority_values[j] = np.clip(
                    genome.priority_values[j] + np.random.uniform(-0.05, 0.05), 0.0, 1.0
                )

        self._enforce_surface_priority(genome.priority_values)
        self._restore_locks(genome.master_angles)
        return genome

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _restore_locks(self, angles: np.ndarray) -> None:
        locked_vals = self.master_template.angles[self.master_template.fixed_mask]
        angles[self.master_template.fixed_mask] = locked_vals

    def _enforce_surface_priority(self, priorities: np.ndarray) -> None:
        if priorities.size == 0:
            return
        priorities[0] = max(priorities[0], self.surface_priority)
        priorities[-1] = max(priorities[-1], self.surface_priority)

    def _validate_user_locks(self) -> None:
        locked_angles = self.master_template.angles[self.master_template.fixed_mask]
        if locked_angles.size > 0 and not np.isin(locked_angles, self.allowed_angles).all():
            raise ValueError("User locks contain unsupported angles. Allowed: 0, 90, 45, -45.")
