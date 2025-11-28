"""
Selection operators for genetic algorithm.

Implements various selection strategies for parent selection.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Tuple, TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from ..chromosome import Chromosome
    from ..population import Population


class SelectionOperator(ABC):
    """Abstract base class for selection operators."""

    @abstractmethod
    def select(self, population: "Population", count: int) -> List["Chromosome"]:
        """
        Select chromosomes from population.
        
        Args:
            population: Population to select from
            count: Number of chromosomes to select
            
        Returns:
            List of selected chromosomes
        """
        raise NotImplementedError

    def select_pair(self, population: "Population") -> Tuple["Chromosome", "Chromosome"]:
        """Select two parents for crossover."""
        selected = self.select(population, 2)
        return selected[0], selected[1]


class TournamentSelection(SelectionOperator):
    """
    Tournament selection.
    
    Randomly select k individuals, return the best one.
    Larger k = more selection pressure.
    """

    def __init__(self, tournament_size: int = 3):
        self.tournament_size = tournament_size

    def select(self, population: "Population", count: int) -> List["Chromosome"]:
        selected: List[Chromosome] = []

        for _ in range(count):
            contestants = np.random.choice(len(population), size=min(self.tournament_size, len(population)), replace=False)
            best_idx = max(contestants, key=lambda i: population[i].fitness or float("-inf"))
            selected.append(population[best_idx].copy())

        return selected


class RouletteWheelSelection(SelectionOperator):
    """
    Roulette wheel (fitness proportionate) selection.
    
    Selection probability proportional to fitness.
    Handles negative fitness by shifting.
    """

    def select(self, population: "Population", count: int) -> List["Chromosome"]:
        fitnesses = np.array([c.fitness or 0 for c in population])

        min_fitness = fitnesses.min()
        if min_fitness < 0:
            fitnesses = fitnesses - min_fitness + 1

        total = fitnesses.sum()
        if total == 0:
            probabilities = np.ones(len(population)) / len(population)
        else:
            probabilities = fitnesses / total

        indices = np.random.choice(len(population), size=count, replace=True, p=probabilities)

        return [population[i].copy() for i in indices]


class RankSelection(SelectionOperator):
    """
    Rank-based selection.
    
    Selection probability based on rank, not absolute fitness.
    More stable than roulette for varying fitness scales.
    """

    def __init__(self, selection_pressure: float = 2.0):
        """
        Args:
            selection_pressure: Higher = more pressure on top ranks (1.0-2.0)
        """
        self.selection_pressure = selection_pressure

    def select(self, population: "Population", count: int) -> List["Chromosome"]:
        n = len(population)

        population.sort_by_fitness()

        s = self.selection_pressure
        ranks = np.arange(n)
        probabilities = (2 - s) / n + 2 * ranks * (s - 1) / (n * (n - 1) + 1e-10)
        probabilities = probabilities / probabilities.sum()
        probabilities = probabilities[::-1]

        indices = np.random.choice(n, size=count, replace=True, p=probabilities)

        return [population[i].copy() for i in indices]


class ElitistSelection(SelectionOperator):
    """
    Elitist selection.
    
    Always includes top performers, fills rest randomly.
    """

    def __init__(self, elite_count: int = 5):
        self.elite_count = elite_count

    def select(self, population: "Population", count: int) -> List["Chromosome"]:
        population.sort_by_fitness()

        selected: List[Chromosome] = []

        elite = min(self.elite_count, count, len(population))
        for i in range(elite):
            selected.append(population[i].copy())

        remaining = count - elite
        if remaining > 0:
            indices = np.random.choice(len(population), size=remaining, replace=True)
            for i in indices:
                selected.append(population[i].copy())

        return selected


def create_selection_operator(method: str, **kwargs) -> SelectionOperator:
    """
    Factory function for selection operators.
    
    Args:
        method: 'tournament', 'roulette', 'rank', or 'elitist'
        **kwargs: Operator-specific parameters
    """
    operators = {
        "tournament": TournamentSelection,
        "roulette": RouletteWheelSelection,
        "rank": RankSelection,
        "elitist": ElitistSelection,
    }

    if method not in operators:
        raise ValueError(f"Unknown selection method: {method}")

    return operators[method](**kwargs)
