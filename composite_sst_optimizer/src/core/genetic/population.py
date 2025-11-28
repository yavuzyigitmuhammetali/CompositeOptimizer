"""
Population management for genetic algorithm.

Handles population initialization, statistics, and evolution tracking.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Callable, Iterator, List, Optional, TYPE_CHECKING, Tuple

import numpy as np

from .chromosome import Chromosome, ChromosomeFactory
from ..constants import Defaults

if TYPE_CHECKING:
    from ..rules.fitness import FitnessCalculator


@dataclass
class PopulationStats:
    """Statistics for current population."""

    generation: int
    best_fitness: float
    worst_fitness: float
    average_fitness: float
    std_fitness: float
    feasible_count: int
    total_count: int
    diversity: float  # Unique chromosomes / total

    @property
    def feasible_ratio(self) -> float:
        """Ratio of feasible solutions."""
        return self.feasible_count / max(1, self.total_count)


@dataclass
class EvolutionHistory:
    """Tracks evolution progress over generations."""

    best_fitness_history: List[float] = field(default_factory=list)
    average_fitness_history: List[float] = field(default_factory=list)
    diversity_history: List[float] = field(default_factory=list)
    best_chromosome: Optional[Chromosome] = None
    best_generation: int = 0
    generations_without_improvement: int = 0

    def update(self, stats: PopulationStats, best: Chromosome) -> None:
        """Update history with new generation stats."""
        self.best_fitness_history.append(stats.best_fitness)
        self.average_fitness_history.append(stats.average_fitness)
        self.diversity_history.append(stats.diversity)

        if self.best_chromosome is None or (best.fitness is not None and best.fitness > (self.best_chromosome.fitness or float("-inf"))):
            self.best_chromosome = best.copy()
            self.best_generation = stats.generation
            self.generations_without_improvement = 0
        else:
            self.generations_without_improvement += 1

    def get_improvement_rate(self, window: int = 100) -> float:
        """Calculate improvement rate over last N generations."""
        if len(self.best_fitness_history) < window:
            return 0.0

        recent = self.best_fitness_history[-window:]
        if recent[0] == 0:
            return 0.0

        return (recent[-1] - recent[0]) / abs(recent[0])


class Population:
    """
    Population of chromosomes for GA evolution.
    
    Manages:
    - Chromosome storage and access
    - Fitness evaluation (with parallel support)
    - Population statistics
    - Elite preservation
    """

    def __init__(self, size: int, factory: ChromosomeFactory, elite_ratio: float = 0.1):
        self.size = size
        self.factory = factory
        self.elite_ratio = elite_ratio

        self.chromosomes: List[Chromosome] = []
        self.generation = 0
        self.history = EvolutionHistory()

        self._sorted = False

    def initialize(self) -> None:
        """Initialize population with random chromosomes."""
        self.chromosomes = []
        for _ in range(self.size):
            chrom = self.factory.create_random(generation=0)
            self.chromosomes.append(chrom)
        self._sorted = False

    def evaluate_all(self, fitness_calculator: "FitnessCalculator", parallel: bool = True, num_workers: Optional[int] = None) -> None:
        """
        Evaluate fitness for all chromosomes.
        
        Args:
            fitness_calculator: Fitness calculator instance
            parallel: Whether to use parallel evaluation
            num_workers: Number of parallel workers (None = auto)
        """
        to_evaluate = [c for c in self.chromosomes if c.fitness is None]

        if not to_evaluate:
            return

        if parallel and len(to_evaluate) > 10:
            self._evaluate_parallel(to_evaluate, fitness_calculator, num_workers)
        else:
            self._evaluate_sequential(to_evaluate, fitness_calculator)

        self._sorted = False

    def _evaluate_sequential(self, chromosomes: List[Chromosome], fitness_calculator: "FitnessCalculator") -> None:
        """Evaluate chromosomes sequentially."""
        for chrom in chromosomes:
            laminate = chrom.to_laminate()
            result = fitness_calculator.calculate_laminate_fitness(laminate)
            chrom.fitness = result.fitness

    def _evaluate_parallel(self, chromosomes: List[Chromosome], fitness_calculator: "FitnessCalculator", num_workers: Optional[int]) -> None:
        """Evaluate chromosomes in parallel."""
        workers = num_workers or min(8, len(chromosomes))

        def evaluate_one(chrom: Chromosome) -> Tuple[Chromosome, float]:
            laminate = chrom.to_laminate()
            result = fitness_calculator.calculate_laminate_fitness(laminate)
            return chrom, result.fitness

        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(evaluate_one, c): c for c in chromosomes}

            for future in as_completed(futures):
                chrom, fitness = future.result()
                chrom.fitness = fitness

    def sort_by_fitness(self) -> None:
        """Sort population by fitness (descending)."""
        if not self._sorted:
            self.chromosomes.sort(key=lambda c: c.fitness or float("-inf"), reverse=True)
            self._sorted = True

    def get_best(self, n: int = 1) -> List[Chromosome]:
        """Get top N chromosomes."""
        self.sort_by_fitness()
        return self.chromosomes[:n]

    def get_worst(self, n: int = 1) -> List[Chromosome]:
        """Get bottom N chromosomes."""
        self.sort_by_fitness()
        return self.chromosomes[-n:]

    def get_elite(self) -> List[Chromosome]:
        """Get elite chromosomes to preserve."""
        elite_count = max(1, int(self.size * self.elite_ratio))
        return self.get_best(elite_count)

    def get_stats(self) -> PopulationStats:
        """Calculate population statistics."""
        fitnesses = [c.fitness for c in self.chromosomes if c.fitness is not None]

        if not fitnesses:
            return PopulationStats(
                generation=self.generation,
                best_fitness=0,
                worst_fitness=0,
                average_fitness=0,
                std_fitness=0,
                feasible_count=0,
                total_count=len(self.chromosomes),
                diversity=0,
            )

        feasible_count = sum(1 for f in fitnesses if f > 0)
        unique = len(set(c.get_hash() for c in self.chromosomes))
        diversity = unique / len(self.chromosomes)

        return PopulationStats(
            generation=self.generation,
            best_fitness=max(fitnesses),
            worst_fitness=min(fitnesses),
            average_fitness=float(np.mean(fitnesses)),
            std_fitness=float(np.std(fitnesses)),
            feasible_count=feasible_count,
            total_count=len(self.chromosomes),
            diversity=diversity,
        )

    def replace_population(self, new_chromosomes: List[Chromosome]) -> None:
        """Replace population with new chromosomes."""
        self.chromosomes = new_chromosomes
        self._sorted = False

    def add_chromosome(self, chrom: Chromosome) -> None:
        """Add a chromosome to population."""
        self.chromosomes.append(chrom)
        self._sorted = False

    def remove_worst(self, n: int = 1) -> None:
        """Remove worst N chromosomes."""
        self.sort_by_fitness()
        self.chromosomes = self.chromosomes[:-n]

    def inject_random(self, n: int) -> None:
        """Inject N random chromosomes into population."""
        for _ in range(n):
            chrom = self.factory.create_random(generation=self.generation)
            self.chromosomes.append(chrom)
        self._sorted = False

    def next_generation(self) -> None:
        """Increment generation counter."""
        self.generation += 1
        for chrom in self.chromosomes:
            if chrom.fitness is None:
                chrom.generation = self.generation

    def update_history(self) -> None:
        """Update evolution history with current stats."""
        stats = self.get_stats()
        best = self.get_best(1)[0]
        self.history.update(stats, best)

    def __len__(self) -> int:
        return len(self.chromosomes)

    def __iter__(self) -> Iterator[Chromosome]:
        return iter(self.chromosomes)

    def __getitem__(self, index: int) -> Chromosome:
        return self.chromosomes[index]
