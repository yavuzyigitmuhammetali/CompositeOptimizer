"""Comprehensive tests for genetic operators."""
from __future__ import annotations

import numpy as np
import pytest

from src.core.constants import Angle
from src.core.genetic.chromosome import Chromosome, Gene
from src.core.genetic.operators.crossover import SinglePointCrossover, TwoPointCrossover, UniformCrossover
from src.core.genetic.operators.mutation import AngleChangeMutation, CompositeMutation, SwapMutation
from src.core.genetic.operators.selection import RankSelection, RouletteWheelSelection, TournamentSelection


def create_test_chromosome(angles: list, fitness: float = 0.0) -> Chromosome:
    """Helper to create test chromosome."""
    genes = [Gene(Angle(a), False, i) for i, a in enumerate(angles)]
    chrom = Chromosome(genes=genes, full_ply_count=len(angles) * 2)
    chrom.fitness = fitness
    return chrom


class TestSelection:
    def test_tournament_selection(self) -> None:
        np.random.seed(42)

        chroms = [
            create_test_chromosome([45, -45, 0, 90], fitness=100),
            create_test_chromosome([0, 90, 45, -45], fitness=50),
            create_test_chromosome([90, 0, -45, 45], fitness=25),
            create_test_chromosome([45, 0, 90, -45], fitness=10),
        ]

        class MockPop:
            def __init__(self, chroms):
                self.chromosomes = chroms

            def __len__(self):
                return len(self.chromosomes)

            def __getitem__(self, i):
                return self.chromosomes[i]

            def sort_by_fitness(self):
                self.chromosomes.sort(key=lambda c: c.fitness, reverse=True)

        pop = MockPop(chroms)
        selector = TournamentSelection(tournament_size=2)

        selected = selector.select(pop, 10)

        assert len(selected) == 10

    def test_roulette_selection_handles_negative(self) -> None:
        chroms = [
            create_test_chromosome([45, -45, 0, 90], fitness=-100),
            create_test_chromosome([0, 90, 45, -45], fitness=-50),
            create_test_chromosome([90, 0, -45, 45], fitness=0),
        ]

        class MockPop:
            def __init__(self, chroms):
                self.chromosomes = chroms

            def __len__(self):
                return len(self.chromosomes)

            def __getitem__(self, i):
                return self.chromosomes[i]

        pop = MockPop(chroms)
        selector = RouletteWheelSelection()

        selected = selector.select(pop, 5)
        assert len(selected) == 5


class TestCrossover:
    def test_single_point_crossover(self) -> None:
        np.random.seed(42)

        parent1 = create_test_chromosome([0, 0, 0, 0])
        parent2 = create_test_chromosome([90, 90, 90, 90])

        crossover = SinglePointCrossover(crossover_rate=1.0)
        child1, child2 = crossover.crossover(parent1, parent2)

        angles1 = [g.angle.value for g in child1.genes]
        angles2 = [g.angle.value for g in child2.genes]

        has_mix = (0 in angles1 and 90 in angles1) or (0 in angles2 and 90 in angles2)
        assert has_mix or angles1 != [0, 0, 0, 0]

    def test_crossover_respects_locks(self) -> None:
        genes1 = [
            Gene(Angle.DEG_0, locked=True, index=0),
            Gene(Angle.DEG_0, locked=False, index=1),
            Gene(Angle.DEG_0, locked=False, index=2),
            Gene(Angle.DEG_0, locked=False, index=3),
        ]
        genes2 = [
            Gene(Angle.DEG_90, locked=True, index=0),
            Gene(Angle.DEG_90, locked=False, index=1),
            Gene(Angle.DEG_90, locked=False, index=2),
            Gene(Angle.DEG_90, locked=False, index=3),
        ]

        parent1 = Chromosome(genes=genes1, full_ply_count=8)
        parent2 = Chromosome(genes=genes2, full_ply_count=8)

        crossover = SinglePointCrossover(crossover_rate=1.0)
        child1, child2 = crossover.crossover(parent1, parent2)

        assert child1.genes[0].angle == Angle.DEG_0
        assert child2.genes[0].angle == Angle.DEG_90

    def test_no_crossover_when_rate_zero(self) -> None:
        parent1 = create_test_chromosome([0, 0, 0, 0])
        parent2 = create_test_chromosome([90, 90, 90, 90])

        crossover = SinglePointCrossover(crossover_rate=0.0)
        child1, child2 = crossover.crossover(parent1, parent2)

        assert [g.angle for g in child1.genes] == [g.angle for g in parent1.genes]
        assert [g.angle for g in child2.genes] == [g.angle for g in parent2.genes]


class TestMutation:
    def test_swap_mutation(self) -> None:
        np.random.seed(42)

        chrom = create_test_chromosome([0, 45, 90, -45])
        original_angles = [g.angle for g in chrom.genes]

        mutator = SwapMutation(mutation_rate=1.0)
        mutated = mutator.mutate(chrom)

        new_angles = [g.angle for g in mutated.genes]

        assert sorted(new_angles, key=lambda a: a.value) == sorted(original_angles, key=lambda a: a.value)

    def test_angle_change_mutation(self) -> None:
        np.random.seed(42)

        chrom = create_test_chromosome([0, 0, 0, 0])

        mutator = AngleChangeMutation(mutation_rate=1.0, genes_to_mutate=2)
        mutated = mutator.mutate(chrom)

        angles = [g.angle for g in mutated.genes]
        assert len(angles) == 4

    def test_mutation_respects_locks(self) -> None:
        genes = [
            Gene(Angle.DEG_0, locked=True, index=0),
            Gene(Angle.DEG_45, locked=False, index=1),
            Gene(Angle.DEG_90, locked=False, index=2),
            Gene(Angle.DEG_NEG45, locked=False, index=3),
        ]
        chrom = Chromosome(genes=genes, full_ply_count=8)

        mutator = SwapMutation(mutation_rate=1.0)

        for _ in range(10):
            mutated = mutator.mutate(chrom.copy())
            assert mutated.genes[0].angle == Angle.DEG_0

    def test_composite_mutation(self) -> None:
        np.random.seed(42)

        chrom = create_test_chromosome([0, 45, 90, -45])

        mutator = CompositeMutation(mutation_rate=1.0)
        mutated = mutator.mutate(chrom)

        assert mutated.half_length == 4
