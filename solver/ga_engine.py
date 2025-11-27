"""
Genetic Algorithm Engine - Phase 9.6 Update.
Now respects all rule flags including disorientation_rule.
"""
import numpy as np
import random
from dataclasses import dataclass
from typing import List, Dict, Optional, Any, Tuple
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
        new_genome = DualChromosome(self.master_angles.copy(), self.priority_values.copy())
        # Preserve fitness details if they exist
        if hasattr(self, '_fitness_details'):
            new_genome._fitness_details = self._fitness_details.copy()
        return new_genome


class HybridAnytimeGeneticOptimizer:
    """
    Anytime evolutionary engine for the Master Ply architecture.

    Phase 1 (Stability): Priority vector is frozen; only angles mutate.
    Phase 2 (Exploration): Priority vector mutations are enabled to search
    for better drop orderings/topologies.

    Phase 11 (Hemi-Helix):
    - Supports symmetry_mode for topological symmetry enforcement
    - In symmetric mode, evolves half-size priority vectors representing symmetric pairs
    - Guarantees visual symmetry by construction (drops entire pairs {i, N-1-i})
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
        panel_target_counts: Optional[np.ndarray] = None,
        solver_config: Optional['SolverConfiguration'] = None,
        symmetry_mode: bool = False,
    ) -> None:
        self.master_template = master_sequence
        self.panel_ply_counts = panel_ply_counts
        self.config = config
        self.pop_size = pop_size
        self.mutation_rate = mutation_rate
        self.priority_mutation_rate = priority_mutation_rate
        self.freeze_priority_generations = freeze_priority_generations
        self.surface_priority = surface_priority
        self.symmetry_mode = symmetry_mode

        # Create priority template with symmetry mode
        self.priority_template = PriorityVector.center_out(
            master_sequence.max_plies,
            surface_priority=surface_priority,
            symmetry_mode=symmetry_mode
        )

        self.population: List[DualChromosome] = []
        self.best: Optional[DualChromosome] = None
        self.best_fitness: Tuple[float, float] = (-float("inf"), -float("inf"))
        self.allowed_angles = np.array([0, 90, 45, -45], dtype=np.int8)

        # Calculate mutable indices for priority vector
        if symmetry_mode:
            # In symmetry mode, work with half-size vector
            # Exclude first element (surface pair) from mutation
            half_size = (master_sequence.max_plies + 1) // 2
            self.priority_mutable_indices = (
                np.arange(1, half_size)
                if half_size > 1 else np.array([], dtype=np.int64)
            )
        else:
            # In full mode, exclude first and last (surface plies) from mutation
            self.priority_mutable_indices = (
                np.arange(1, master_sequence.max_plies - 1)
                if master_sequence.max_plies > 2 else np.array([], dtype=np.int64)
            )

        # NEW: Store panel targets and solver config
        self.panel_target_counts = panel_target_counts

        if solver_config is None:
            from core.matrix_model import SolverConfiguration
            self.solver_config = SolverConfiguration.from_rule_config(config)
        else:
            self.solver_config = solver_config

        self.config_array = self.solver_config.to_array()

        self._validate_user_locks()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def evolve(self, generations: int = 100) -> DualChromosome:
        """
        Run the hybrid anytime loop for a fixed number of generations.

        CRITICAL FIX: Uses tuple comparison for lexicographic fitness.
        """
        if not self.population:
            self._initialize_population()

        for gen in range(generations):
            allow_priority_mutation = gen >= self.freeze_priority_generations

            # Evaluate fitness (returns tuples)
            fitness_scores = [self._calculate_fitness(ind) for ind in self.population]

            # Find best using Python's max (handles tuples lexicographically)
            best_score = max(fitness_scores)
            best_idx = fitness_scores.index(best_score)

            # Update best if improved (tuple comparison is lexicographic by default)
            if best_score > self.best_fitness:
                self.best_fitness = best_score
                self.best = self.population[best_idx].copy()

            # Elitism: keep the current best
            new_pop = [self.population[best_idx].copy()]

            while len(new_pop) < self.pop_size:
                parent1 = self._tournament_select(fitness_scores)
                parent2 = self._tournament_select(fitness_scores)
                child = self._crossover(parent1, parent2)
                child = self._smart_mutate(child, allow_priority_mutation)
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
    def _calculate_fitness(self, genome: DualChromosome) -> Tuple[float, float]:
        """
        Compute lexicographic fitness using TUPLE comparison.

        NEW BEHAVIOR (CRITICAL FIX):
        - Returns tuple: (-hard_score, -soft_score)
        - Negative values because Python's max() picks highest values
        - Lower penalties = better = more negative = "higher" in max()
        - Example: (-2, -50) > (-2, -100) (same hard, better soft)
        -          (-1, -5000) > (-2, -10) (better hard dominates)

        Phase 11 Update (Hemi-Helix):
        - Wraps priority_values in PriorityVector for symmetry mode detection

        Returns:
            Tuple[float, float]: (-hard_penalty, -soft_penalty) for lexicographic comparison
        """
        # Wrap priority values in PriorityVector for generate_topology
        if self.symmetry_mode:
            priority_vec = PriorityVector(
                genome.priority_values,
                surface_priority=self.surface_priority,
                symmetry_mode=True,
                full_size=self.master_template.max_plies
            )
        else:
            priority_vec = PriorityVector(
                genome.priority_values,
                surface_priority=self.surface_priority
            )

        # Generate topology
        master_seq = MasterSequence(genome.master_angles)
        mask = generate_topology(master_seq, priority_vec, self.panel_ply_counts)

        # Prepare parameters
        contig_limit = self.config.max_contiguity if self.config.max_contiguity > 0 else 10**6
        dis_limit = 45 if self.config.disorientation_rule else 10**6

        # Call new vectorized fitness (returns hard, soft)
        hard_score, soft_score, details = evaluate_vectorized(
            mask,
            genome.master_angles,
            target_counts_tensor=self.panel_target_counts,
            max_contiguity=contig_limit,
            disorientation_limit=dis_limit,
            config_array=self.config_array,
            aggregation="worst",
        )

        # Store details for debugging
        if not hasattr(genome, '_fitness_details'):
            genome._fitness_details = {}
        genome._fitness_details = details

        # Return negative penalties (lower penalty = better = more negative = "higher" for max())
        return (-hard_score, -soft_score)

    # ------------------------------------------------------------------
    # Genetic operators
    # ------------------------------------------------------------------
    def _tournament_select(self, fitness_scores: List[Tuple[float, float]], k: int = 3) -> DualChromosome:
        """
        Tournament selection with lexicographic tuple comparison.

        Python's max() naturally handles tuple comparison lexicographically:
        - First compares first element (hard penalty)
        - If equal, compares second element (soft penalty)
        """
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

    def _smart_mutate(self, genome: DualChromosome, allow_priority: bool) -> DualChromosome:
        """
        Topology-aware mutation: directs changes toward fixing target count violations.

        Algorithm:
        1. Evaluate current genome to identify violated panels
        2. For violated panels, identify critical genes (master indices present in panel)
        3. With probability P, mutate a critical gene to a missing angle
        4. Fallback: standard random mutation

        Rationale:
        - Guides search toward feasible solutions
        - Exploits topology knowledge (which master genes affect which panels)
        - Maintains genetic diversity via probabilistic application

        Args:
            genome: DualChromosome to mutate
            allow_priority: Whether to mutate priority vector

        Returns:
            DualChromosome: Mutated genome
        """
        SMART_MUTATION_PROB = 0.5  # 50% chance of smart mutation (increased for better exploration)

        # Standard angle mutation (always applied with mutation_rate)
        if random.random() < self.mutation_rate and len(self.master_template.mutable_indices) > 0:

            # Try smart mutation if targets are defined
            if (random.random() < SMART_MUTATION_PROB and
                self.panel_target_counts is not None):

                # Identify violations
                violated_info = self._identify_violations(genome)

                if violated_info is not None:
                    # Smart mutation: fix a violation
                    self._apply_smart_mutation(genome, violated_info)
                else:
                    # No violations: standard random mutation
                    self._apply_random_angle_mutation(genome)
            else:
                # Fallback: standard mutation
                self._apply_random_angle_mutation(genome)

        # Priority vector mutation (unchanged)
        if allow_priority and len(self.priority_mutable_indices) >= 2:
            if random.random() < self.priority_mutation_rate:
                i, j = random.sample(list(self.priority_mutable_indices), 2)
                genome.priority_values[i], genome.priority_values[j] = (
                    genome.priority_values[j],
                    genome.priority_values[i],
                )
                genome.priority_values[i] = np.clip(
                    genome.priority_values[i] + np.random.uniform(-0.05, 0.05), 0.0, 1.0
                )
                genome.priority_values[j] = np.clip(
                    genome.priority_values[j] + np.random.uniform(-0.05, 0.05), 0.0, 1.0
                )

        self._enforce_surface_priority(genome.priority_values)
        self._restore_locks(genome.master_angles)
        return genome

    def _identify_violations(self, genome: DualChromosome) -> Optional[Dict[str, Any]]:
        """
        Identify panels with target count violations.

        Returns:
            dict with:
                'panel_idx': int, index of worst violated panel
                'angle_deficit': int, angle (0/90/45/-45) that is under target
                'critical_genes': np.ndarray, master indices in this panel
            or None if no violations
        """
        from solver.fitness_vectorized import _compact_panels

        # Wrap priority values for generate_topology
        if self.symmetry_mode:
            priority_vec = PriorityVector(
                genome.priority_values,
                surface_priority=self.surface_priority,
                symmetry_mode=True,
                full_size=self.master_template.max_plies
            )
        else:
            priority_vec = PriorityVector(
                genome.priority_values,
                surface_priority=self.surface_priority
            )

        # Generate topology for this genome
        master_seq = MasterSequence(genome.master_angles)
        mask = generate_topology(master_seq, priority_vec, self.panel_ply_counts)

        # Compact and count angles
        compacted, valid_mask, counts = _compact_panels(mask, genome.master_angles)

        # Count actual angles per panel
        angles_of_interest = np.array([0, 90, 45, -45], dtype=np.int8)
        n_panels = compacted.shape[0]
        actual_counts = np.zeros((n_panels, 4), dtype=np.int64)

        for angle_idx, angle_val in enumerate(angles_of_interest):
            matches = (compacted == angle_val) & valid_mask
            actual_counts[:, angle_idx] = matches.sum(axis=1)

        # CRITICAL FIX: Ignore targets marked as -1 (free/unconstrained)
        active_targets = (self.panel_target_counts >= 0)

        # Find violations (actual < target) only for active targets
        deficit = self.panel_target_counts - actual_counts
        deficit = np.clip(deficit, 0, None)  # Only count deficits, not excesses
        deficit = np.where(active_targets, deficit, 0)  # Zero out ignored targets

        # Identify worst panel (max total deficit)
        total_deficit_per_panel = deficit.sum(axis=1)

        if total_deficit_per_panel.max() == 0:
            return None  # No violations

        worst_panel = int(np.argmax(total_deficit_per_panel))

        # Find angle with largest deficit in worst panel
        angle_deficits = deficit[worst_panel]
        if angle_deficits.max() == 0:
            return None

        deficit_angle_idx = int(np.argmax(angle_deficits))
        deficit_angle = int(angles_of_interest[deficit_angle_idx])

        # Identify critical genes: master indices where mask[worst_panel, i] == True
        critical_genes = np.where(mask[worst_panel])[0]

        # Further filter: only mutable genes
        mutable_mask = np.isin(critical_genes, self.master_template.mutable_indices)
        critical_mutable = critical_genes[mutable_mask]

        if len(critical_mutable) == 0:
            return None  # No mutable genes in this panel

        return {
            'panel_idx': worst_panel,
            'angle_deficit': deficit_angle,
            'critical_genes': critical_mutable,
        }

    def _apply_smart_mutation(self, genome: DualChromosome, violation_info: Dict[str, Any]) -> None:
        """
        Apply directed mutation to fix a violation.

        Args:
            genome: DualChromosome to mutate (in-place)
            violation_info: dict from _identify_violations
        """
        angle_deficit = violation_info['angle_deficit']
        critical_genes = violation_info['critical_genes']

        # Pick a random critical gene
        target_idx = int(np.random.choice(critical_genes))

        # Mutate it to the deficit angle
        genome.master_angles[target_idx] = np.int8(angle_deficit)

    def _apply_random_angle_mutation(self, genome: DualChromosome) -> None:
        """Standard random angle mutation."""
        idx = int(random.choice(self.master_template.mutable_indices))
        genome.master_angles[idx] = np.int8(random.choice(self.allowed_angles))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _restore_locks(self, angles: np.ndarray) -> None:
        locked_vals = self.master_template.angles[self.master_template.fixed_mask]
        angles[self.master_template.fixed_mask] = locked_vals

    def _enforce_surface_priority(self, priorities: np.ndarray) -> None:
        """
        Enforce high priority for surface plies.

        In symmetry mode, only the first element (representing surface pair {0, N-1})
        needs to be enforced since it represents both surfaces.
        """
        if priorities.size == 0:
            return

        if self.symmetry_mode:
            # In symmetry mode, first element represents surface pair {0, N-1}
            priorities[0] = max(priorities[0], self.surface_priority)
        else:
            # In full mode, enforce both surface plies
            priorities[0] = max(priorities[0], self.surface_priority)
            priorities[-1] = max(priorities[-1], self.surface_priority)

    def _validate_user_locks(self) -> None:
        locked_angles = self.master_template.angles[self.master_template.fixed_mask]
        if locked_angles.size > 0 and not np.isin(locked_angles, self.allowed_angles).all():
            raise ValueError("User locks contain unsupported angles. Allowed: 0, 90, 45, -45.")

    def get_topology_stats(self) -> Dict[str, Any]:
        """
        Analyze topology of current best solution.

        Returns:
            dict with:
                - panel_angles: per-panel angle distributions
                - panel_violations: panels with target violations
                - critical_gene_map: which master genes affect which panels

        Usage: Debugging and visualization
        """
        if self.best is None:
            return {}

        from solver.fitness_vectorized import _compact_panels

        # Wrap priority values for generate_topology
        if self.symmetry_mode:
            priority_vec = PriorityVector(
                self.best.priority_values,
                surface_priority=self.surface_priority,
                symmetry_mode=True,
                full_size=self.master_template.max_plies
            )
        else:
            priority_vec = PriorityVector(
                self.best.priority_values,
                surface_priority=self.surface_priority
            )

        master_seq = MasterSequence(self.best.master_angles)
        mask = generate_topology(master_seq, priority_vec, self.panel_ply_counts)

        compacted, valid_mask, counts = _compact_panels(mask, self.best.master_angles)

        # Count angles per panel
        angles_of_interest = np.array([0, 90, 45, -45], dtype=np.int8)
        n_panels = compacted.shape[0]
        actual_counts = np.zeros((n_panels, 4), dtype=np.int64)

        for angle_idx, angle_val in enumerate(angles_of_interest):
            matches = (compacted == angle_val) & valid_mask
            actual_counts[:, angle_idx] = matches.sum(axis=1)

        # Build stats
        panel_angles = {}
        for panel_idx in range(n_panels):
            panel_angles[panel_idx] = {
                '0°': int(actual_counts[panel_idx, 0]),
                '90°': int(actual_counts[panel_idx, 1]),
                '+45°': int(actual_counts[panel_idx, 2]),
                '-45°': int(actual_counts[panel_idx, 3]),
            }

        # Identify violations (ignore targets marked as -1)
        panel_violations = []
        if self.panel_target_counts is not None:
            for panel_idx in range(n_panels):
                for angle_idx, angle in enumerate(angles_of_interest):
                    actual = actual_counts[panel_idx, angle_idx]
                    target = self.panel_target_counts[panel_idx, angle_idx]
                    # CRITICAL FIX: Skip ignored targets (-1 = free/unconstrained)
                    if target >= 0 and actual != target:
                        panel_violations.append({
                            'panel': panel_idx,
                            'angle': int(angle),
                            'actual': int(actual),
                            'target': int(target),
                            'deficit': int(target - actual),
                        })

        # Critical gene map: which master genes appear in which panels
        critical_gene_map = {}
        for gene_idx in range(len(self.best.master_angles)):
            panels = np.where(mask[:, gene_idx])[0].tolist()
            critical_gene_map[gene_idx] = panels

        return {
            'panel_angles': panel_angles,
            'panel_violations': panel_violations,
            'critical_gene_map': critical_gene_map,
            'mask_shape': mask.shape,
        }
