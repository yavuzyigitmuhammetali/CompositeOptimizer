"""
Mutation operators for genetic algorithm.

Implements various mutation strategies for introducing variation.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Mapping, Any

import numpy as np

from ...constants import Angle
from ...utils.angle_utils import get_valid_next_angles

if TYPE_CHECKING:
    from ..chromosome import Chromosome


class MutationOperator(ABC):
    """Abstract base class for mutation operators."""

    def __init__(self, mutation_rate: float = 0.1):
        self.mutation_rate = mutation_rate

    @abstractmethod
    def mutate(self, chromosome: "Chromosome") -> "Chromosome":
        """
        Apply mutation to chromosome.
        
        Args:
            chromosome: Chromosome to mutate (modified in place)
            
        Returns:
            Mutated chromosome
        """
        raise NotImplementedError

    def should_mutate(self) -> bool:
        """Check if mutation should occur."""
        return np.random.random() < self.mutation_rate


class SwapMutation(MutationOperator):
    """
    Swap mutation.
    
    Randomly swap two genes (preserves angle counts).
    """

    def mutate(self, chromosome: "Chromosome") -> "Chromosome":
        if not self.should_mutate():
            return chromosome

        free_indices = chromosome.free_indices

        if len(free_indices) < 2:
            return chromosome

        i, j = np.random.choice(free_indices, size=2, replace=False)
        chromosome.swap_genes(int(i), int(j))

        return chromosome


class AngleChangeMutation(MutationOperator):
    """
    Angle change mutation.
    
    Randomly change angle of one or more genes.
    """

    def __init__(self, mutation_rate: float = 0.1, genes_to_mutate: int = 1):
        super().__init__(mutation_rate)
        self.genes_to_mutate = genes_to_mutate

    def mutate(self, chromosome: "Chromosome") -> "Chromosome":
        if not self.should_mutate():
            return chromosome

        free_indices = chromosome.free_indices

        if not free_indices:
            return chromosome

        num_mutations = min(self.genes_to_mutate, len(free_indices))
        indices = np.random.choice(free_indices, size=num_mutations, replace=False)

        for idx in indices:
            new_angle = np.random.choice(list(Angle))
            chromosome.set_gene(int(idx), Angle(new_angle))

        return chromosome


class InsertMutation(MutationOperator):
    """
    Insert mutation.
    
    Remove a gene and insert it at another position.
    """

    def mutate(self, chromosome: "Chromosome") -> "Chromosome":
        if not self.should_mutate():
            return chromosome

        free_indices = chromosome.free_indices

        if len(free_indices) < 2:
            return chromosome

        src, dst = np.random.choice(free_indices, size=2, replace=False)

        if src == dst:
            return chromosome

        angle = chromosome.genes[int(src)].angle

        if src < dst:
            for i in range(int(src), int(dst)):
                if not chromosome.genes[i + 1].locked:
                    chromosome.genes[i].angle = chromosome.genes[i + 1].angle
        else:
            for i in range(int(src), int(dst), -1):
                if not chromosome.genes[i - 1].locked:
                    chromosome.genes[i].angle = chromosome.genes[i - 1].angle

        chromosome.genes[int(dst)].angle = angle
        chromosome.invalidate_cache()

        return chromosome


class StackSwapMutation(MutationOperator):
    """
    Stack swap mutation.
    
    Swap groups of 2-3 adjacent plies (more structural).
    """

    def __init__(self, mutation_rate: float = 0.1, stack_size: int = 2):
        super().__init__(mutation_rate)
        self.stack_size = stack_size

    def mutate(self, chromosome: "Chromosome") -> "Chromosome":
        if not self.should_mutate():
            return chromosome

        n = len(chromosome.genes)

        if n < self.stack_size * 2:
            return chromosome

        valid_starts = []
        for i in range(n - self.stack_size + 1):
            if all(not chromosome.genes[i + j].locked for j in range(self.stack_size)):
                valid_starts.append(i)

        if len(valid_starts) < 2:
            return chromosome

        np.random.shuffle(valid_starts)

        for start1 in valid_starts:
            for start2 in valid_starts:
                if abs(start1 - start2) >= self.stack_size:
                    for j in range(self.stack_size):
                        idx1, idx2 = start1 + j, start2 + j
                        chromosome.genes[idx1].angle, chromosome.genes[idx2].angle = (
                            chromosome.genes[idx2].angle,
                            chromosome.genes[idx1].angle,
                        )

                    chromosome.invalidate_cache()
                    return chromosome

        return chromosome


class GuidedMutation(MutationOperator):
    """
    Guided mutation.
    
    Uses disorientation rule to make valid angle changes.
    """

    def mutate(self, chromosome: "Chromosome") -> "Chromosome":
        if not self.should_mutate():
            return chromosome

        free_indices = chromosome.free_indices

        if not free_indices:
            return chromosome

        idx = int(np.random.choice(free_indices))

        prev_angle = chromosome.genes[idx - 1].angle if idx > 0 else None
        next_angle = chromosome.genes[idx + 1].angle if idx < len(chromosome.genes) - 1 else None

        valid_angles = set(Angle)

        if prev_angle is not None:
            valid_angles &= set(get_valid_next_angles(prev_angle))

        if next_angle is not None:
            valid_angles &= {a for a in Angle if next_angle in get_valid_next_angles(a)}

        if valid_angles:
            new_angle = np.random.choice(list(valid_angles))
            chromosome.set_gene(idx, Angle(new_angle))

        return chromosome


class CompositeMutation(MutationOperator):
    """
    Composite mutation.
    
    Applies multiple mutation types with different probabilities.
    """

    def __init__(
        self,
        mutation_rate: float = 0.1,
        swap_weight: float = 0.4,
        angle_weight: float = 0.3,
        insert_weight: float = 0.2,
        stack_weight: float = 0.1,
    ):
        super().__init__(mutation_rate)

        total = swap_weight + angle_weight + insert_weight + stack_weight
        self.weights = [
            swap_weight / total,
            angle_weight / total,
            insert_weight / total,
            stack_weight / total,
        ]

        self.operators = [
            SwapMutation(mutation_rate=1.0),
            AngleChangeMutation(mutation_rate=1.0),
            InsertMutation(mutation_rate=1.0),
            StackSwapMutation(mutation_rate=1.0),
        ]

    def mutate(self, chromosome: "Chromosome") -> "Chromosome":
        if not self.should_mutate():
            return chromosome

        operator = np.random.choice(self.operators, p=self.weights)
        return operator.mutate(chromosome)


def create_mutation_operator(method: str, **kwargs) -> MutationOperator:
    """
    Factory function for mutation operators.
    
    Args:
        method: 'swap', 'angle', 'insert', 'stack', 'guided', or 'composite'
        **kwargs: Operator-specific parameters
    """
    operators = {
        "swap": SwapMutation,
        "angle": AngleChangeMutation,
        "insert": InsertMutation,
        "stack": StackSwapMutation,
        "guided": GuidedMutation,
        "composite": CompositeMutation,
    }

    if method not in operators:
        raise ValueError(f"Unknown mutation method: {method}")

    return operators[method](**kwargs)


def permutation_mutation(chromosome: np.ndarray, mutation_rate: float = 0.15) -> np.ndarray:
    """
    Swap mutation operator - exchanges positions of two plies.
    
    This is the most effective operator for buckling optimization because:
    - It changes the D-matrix (bending stiffness) without changing mass
    - Outer plies contribute z^3 more to buckling resistance
    - Allows GA to "shuffle" 0°/90° to optimal positions
    
    Research: Le Riche & Haftka (1993) found this MORE effective than angle mutation.
    """
    result = chromosome.copy()
    n_half = len(result)
    
    if np.random.random() < mutation_rate:
        # Select two random positions to swap
        i, j = np.random.choice(n_half, size=2, replace=False)
        result[i], result[j] = result[j], result[i]
    
    return result


def block_swap_mutation(chromosome: np.ndarray, mutation_rate: float = 0.10) -> np.ndarray:
    """
    Swap a block of 2-3 consecutive plies with another block.
    Preserves local ply groupings while exploring different arrangements.
    """
    result = chromosome.copy()
    n_half = len(result)
    
    if n_half < 6 or np.random.random() >= mutation_rate:
        return result
    
    # Random block size (2 or 3)
    max_block = min(3, n_half // 2)
    block_size = np.random.randint(2, max_block + 1)
    
    # Select two non-overlapping block start positions
    max_start = n_half - block_size
    i = np.random.randint(0, max_start)
    
    # Ensure j doesn't overlap with i
    valid_starts = [s for s in range(max_start + 1) if abs(s - i) >= block_size]
    if not valid_starts:
        return result
    
    j = np.random.choice(valid_starts)
    
    # Swap blocks
    block_i = result[i:i+block_size].copy()
    block_j = result[j:j+block_size].copy()
    result[i:i+block_size] = block_j
    result[j:j+block_size] = block_i
    
    return result


def targeted_permutation_mutation(chromosome: np.ndarray, mutation_rate: float = 0.15) -> np.ndarray:
    """
    Smart permutation that tends to move 0°/90° outward and ±45° inward.
    
    This directly optimizes the D-matrix for buckling because:
    - D11, D22 ∝ z³ contribution of 0° and 90° plies
    - Outer plies have 8x more z³ contribution than inner
    """
    result = chromosome.copy()
    n_half = len(result)
    
    if n_half < 4 or np.random.random() >= mutation_rate:
        return result
    
    # Find a 0° or 90° ply in inner region
    inner_start = n_half // 3
    inner_090_indices = [i for i in range(inner_start, n_half) if result[i] in [0, 3]]
    
    # Find a ±45° ply in outer region (but not surface - index 0)
    outer_end = max(1, n_half // 3)
    outer_45_indices = [i for i in range(1, outer_end) if result[i] in [1, 2]]
    
    if inner_090_indices and outer_45_indices:
        # Swap them - moves 0/90 outward, ±45 inward
        i = np.random.choice(inner_090_indices)
        j = np.random.choice(outer_45_indices)
        result[i], result[j] = result[j], result[i]
    else:
        # Fallback to random swap
        i, j = np.random.choice(n_half, size=2, replace=False)
        result[i], result[j] = result[j], result[i]
    
    return result


def composite_mutation(chromosome: np.ndarray, config: Any) -> np.ndarray:
    """
    Combined mutation with research-backed operator weights.
    
    UPDATED: Added targeted permutation for D-matrix optimization.
    """
    result = chromosome.copy()
    
    roll = np.random.random()
    
    if roll < 0.30:
        # Targeted permutation - moves 0/90 outward
        result = targeted_permutation_mutation(result, mutation_rate=0.8)
    elif roll < 0.50:
        # Random permutation - general exploration
        result = permutation_mutation(result, mutation_rate=0.8)
    elif roll < 0.65:
        # Block swap - preserves building blocks
        result = block_swap_mutation(result, mutation_rate=0.8)
    elif roll < 0.90:
        # Angle change - explore new compositions
        mutation_rate = config.get("mutation_rate", 0.05) if isinstance(config, Mapping) else getattr(config, "mutation_rate", 0.05)
        if np.random.random() < mutation_rate:
            idx = np.random.randint(len(result))
            result[idx] = np.random.randint(0, 4)  # 0, 45, -45, 90
    else:
        # Random gene change for diversity
        idx = np.random.randint(len(result))
        result[idx] = np.random.randint(0, 4)
    
    return result
