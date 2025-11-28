"""
Crossover operators for genetic algorithm.

Implements various crossover strategies for combining parent chromosomes.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Tuple, TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from ..chromosome import Chromosome
    from ...constants import Angle


class CrossoverOperator(ABC):
    """Abstract base class for crossover operators."""

    def __init__(self, crossover_rate: float = 0.7):
        self.crossover_rate = crossover_rate

    @abstractmethod
    def crossover(self, parent1: "Chromosome", parent2: "Chromosome") -> Tuple["Chromosome", "Chromosome"]:
        """
        Perform crossover between two parents.
        
        Args:
            parent1: First parent
            parent2: Second parent
            
        Returns:
            Two offspring chromosomes
        """
        raise NotImplementedError

    def should_crossover(self) -> bool:
        """Check if crossover should occur based on rate."""
        return np.random.random() < self.crossover_rate


class SinglePointCrossover(CrossoverOperator):
    """
    Single-point crossover.
    
    Select random point, exchange segments after that point.
    """

    def crossover(self, parent1: "Chromosome", parent2: "Chromosome") -> Tuple["Chromosome", "Chromosome"]:
        if not self.should_crossover():
            return parent1.copy(), parent2.copy()

        child1 = parent1.copy()
        child2 = parent2.copy()

        valid_points = self._get_valid_crossover_points(parent1, parent2)

        if len(valid_points) < 2:
            return child1, child2

        point = int(np.random.choice(valid_points))

        for i in range(point, len(child1.genes)):
            if not child1.genes[i].locked and not child2.genes[i].locked:
                child1.genes[i].angle, child2.genes[i].angle = child2.genes[i].angle, child1.genes[i].angle

        child1.invalidate_cache()
        child2.invalidate_cache()

        return child1, child2

    def _get_valid_crossover_points(self, p1: "Chromosome", p2: "Chromosome") -> List[int]:
        """Get indices where crossover is valid (both parents unlocked)."""
        valid: List[int] = []
        for i in range(len(p1.genes)):
            if not p1.genes[i].locked and not p2.genes[i].locked:
                valid.append(i)
        return valid


class TwoPointCrossover(CrossoverOperator):
    """
    Two-point crossover.
    
    Select two points, exchange segment between them.
    """

    def crossover(self, parent1: "Chromosome", parent2: "Chromosome") -> Tuple["Chromosome", "Chromosome"]:
        if not self.should_crossover():
            return parent1.copy(), parent2.copy()

        child1 = parent1.copy()
        child2 = parent2.copy()

        valid_points = []
        for i in range(len(parent1.genes)):
            if not parent1.genes[i].locked and not parent2.genes[i].locked:
                valid_points.append(i)

        if len(valid_points) < 2:
            return child1, child2

        points = sorted(np.random.choice(valid_points, size=2, replace=False))
        point1, point2 = points

        for i in range(point1, point2 + 1):
            if not child1.genes[i].locked and not child2.genes[i].locked:
                child1.genes[i].angle, child2.genes[i].angle = child2.genes[i].angle, child1.genes[i].angle

        child1.invalidate_cache()
        child2.invalidate_cache()

        return child1, child2


class UniformCrossover(CrossoverOperator):
    """
    Uniform crossover.
    
    Each gene independently swapped with 50% probability.
    """

    def __init__(self, crossover_rate: float = 0.7, swap_probability: float = 0.5):
        super().__init__(crossover_rate)
        self.swap_probability = swap_probability

    def crossover(self, parent1: "Chromosome", parent2: "Chromosome") -> Tuple["Chromosome", "Chromosome"]:
        if not self.should_crossover():
            return parent1.copy(), parent2.copy()

        child1 = parent1.copy()
        child2 = parent2.copy()

        for i in range(len(child1.genes)):
            if child1.genes[i].locked or child2.genes[i].locked:
                continue

            if np.random.random() < self.swap_probability:
                child1.genes[i].angle, child2.genes[i].angle = child2.genes[i].angle, child1.genes[i].angle

        child1.invalidate_cache()
        child2.invalidate_cache()

        return child1, child2


class BalancedCrossover(CrossoverOperator):
    """
    Balanced crossover - preserves balance (+45/-45 counts).
    
    Exchanges matched ±45 pairs together.
    """

    def crossover(self, parent1: "Chromosome", parent2: "Chromosome") -> Tuple["Chromosome", "Chromosome"]:
        from ...constants import Angle

        if not self.should_crossover():
            return parent1.copy(), parent2.copy()

        child1 = parent1.copy()
        child2 = parent2.copy()

        plus45_1 = [i for i, g in enumerate(child1.genes) if g.angle == Angle.DEG_45 and not g.locked]
        minus45_1 = [i for i, g in enumerate(child1.genes) if g.angle == Angle.DEG_NEG45 and not g.locked]

        pairs_to_swap = min(len(plus45_1), len(minus45_1)) // 2

        if pairs_to_swap > 0:
            swap_indices = np.random.choice(min(len(plus45_1), len(minus45_1)), size=pairs_to_swap, replace=False)

            for idx in swap_indices:
                if idx < len(plus45_1):
                    i = plus45_1[idx]
                    if not child2.genes[i].locked:
                        child1.genes[i].angle, child2.genes[i].angle = child2.genes[i].angle, child1.genes[i].angle

                if idx < len(minus45_1):
                    i = minus45_1[idx]
                    if not child2.genes[i].locked:
                        child1.genes[i].angle, child2.genes[i].angle = child2.genes[i].angle, child1.genes[i].angle

        child1.invalidate_cache()
        child2.invalidate_cache()

        return child1, child2


def create_crossover_operator(method: str, **kwargs) -> CrossoverOperator:
    """
    Factory function for crossover operators.
    
    Args:
        method: 'single_point', 'two_point', 'uniform', or 'balanced'
        **kwargs: Operator-specific parameters
    """
    operators = {
        "single_point": SinglePointCrossover,
        "two_point": TwoPointCrossover,
        "uniform": UniformCrossover,
        "balanced": BalancedCrossover,
    }

    if method not in operators:
        raise ValueError(f"Unknown crossover method: {method}")

    return operators[method](**kwargs)
