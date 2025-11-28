from __future__ import annotations

import pytest

from src.core.constants import Angle
from src.core.genetic.chromosome import ChromosomeFactory, Gene, Chromosome
from src.core.genetic.population import Population
from src.core.rules import RuleEngine, FitnessCalculator


def test_population_initialization() -> None:
    factory = ChromosomeFactory(ply_count=8)
    population = Population(size=10, factory=factory, elite_ratio=0.2)
    population.initialize()
    assert len(population) == 10


def test_population_stats() -> None:
    factory = ChromosomeFactory(ply_count=8)
    population = Population(size=5, factory=factory, elite_ratio=0.2)
    population.initialize()

    # Assign fake fitness for stats
    for idx, chrom in enumerate(population):
        chrom.fitness = float(idx)

    stats = population.get_stats()
    assert stats.best_fitness >= stats.worst_fitness
    assert stats.total_count == 5


def test_elite_selection() -> None:
    genes = [Gene(Angle.DEG_0, False, i) for i in range(4)]
    chrom = Chromosome(genes=genes, full_ply_count=8)
    chrom.fitness = 10

    factory = ChromosomeFactory(ply_count=8)
    population = Population(size=3, factory=factory, elite_ratio=0.5)
    population.chromosomes = [chrom.copy() for _ in range(3)]

    elite = population.get_elite()
    assert len(elite) >= 1


def test_inject_random() -> None:
    factory = ChromosomeFactory(ply_count=8)
    population = Population(size=5, factory=factory, elite_ratio=0.2)
    population.initialize()

    original_size = len(population)
    population.inject_random(2)
    assert len(population) == original_size + 2
