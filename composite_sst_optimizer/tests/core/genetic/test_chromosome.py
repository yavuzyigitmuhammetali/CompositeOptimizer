"""Comprehensive tests for Chromosome."""
from __future__ import annotations

import pytest

from src.core.constants import Angle
from src.core.genetic.chromosome import Chromosome, ChromosomeFactory, Gene


class TestGene:
    def test_gene_creation(self) -> None:
        gene = Gene(angle=Angle.DEG_45, locked=False, index=0)
        assert gene.angle == Angle.DEG_45
        assert not gene.locked
        assert gene.index == 0

    def test_gene_copy(self) -> None:
        gene = Gene(angle=Angle.DEG_0, locked=True, index=5)
        copy = gene.copy()
        assert copy.angle == gene.angle
        assert copy.locked == gene.locked
        assert copy is not gene


class TestChromosome:
    def test_chromosome_creation(self) -> None:
        genes = [Gene(Angle.DEG_45, False, i) for i in range(4)]
        chrom = Chromosome(genes=genes, full_ply_count=8)
        assert chrom.half_length == 4
        assert chrom.full_ply_count == 8

    def test_to_laminate_symmetric(self) -> None:
        genes = [
            Gene(Angle.DEG_45, False, 0),
            Gene(Angle.DEG_NEG45, False, 1),
            Gene(Angle.DEG_0, False, 2),
            Gene(Angle.DEG_90, False, 3),
        ]
        chrom = Chromosome(genes=genes, full_ply_count=8)

        laminate = chrom.to_laminate()

        assert laminate.ply_count == 8
        assert laminate.is_symmetric()

        expected_angles = [45, -45, 0, 90, 90, 0, -45, 45]
        actual_angles = [p.angle.value for p in laminate.plies]
        assert actual_angles == expected_angles

    def test_to_laminate_odd_ply_count(self) -> None:
        genes = [
            Gene(Angle.DEG_45, False, 0),
            Gene(Angle.DEG_NEG45, False, 1),
            Gene(Angle.DEG_90, False, 2),
        ]
        chrom = Chromosome(genes=genes, full_ply_count=5)

        laminate = chrom.to_laminate()

        assert laminate.ply_count == 5
        assert laminate.is_symmetric()

    def test_locked_indices(self) -> None:
        genes = [
            Gene(Angle.DEG_45, locked=True, index=0),
            Gene(Angle.DEG_0, locked=False, index=1),
            Gene(Angle.DEG_90, locked=True, index=2),
            Gene(Angle.DEG_NEG45, locked=False, index=3),
        ]
        chrom = Chromosome(genes=genes, full_ply_count=8)

        assert chrom.locked_indices == [0, 2]
        assert chrom.free_indices == [1, 3]

    def test_set_gene_respects_lock(self) -> None:
        genes = [
            Gene(Angle.DEG_45, locked=True, index=0),
            Gene(Angle.DEG_0, locked=False, index=1),
        ]
        chrom = Chromosome(genes=genes, full_ply_count=4)

        assert not chrom.set_gene(0, Angle.DEG_90)
        assert chrom.genes[0].angle == Angle.DEG_45

        assert chrom.set_gene(1, Angle.DEG_90)
        assert chrom.genes[1].angle == Angle.DEG_90

    def test_swap_genes(self) -> None:
        genes = [
            Gene(Angle.DEG_45, False, 0),
            Gene(Angle.DEG_0, False, 1),
        ]
        chrom = Chromosome(genes=genes, full_ply_count=4)

        chrom.swap_genes(0, 1)

        assert chrom.genes[0].angle == Angle.DEG_0
        assert chrom.genes[1].angle == Angle.DEG_45

    def test_random_chromosome(self) -> None:
        chrom = Chromosome.random(ply_count=20, generation=5)

        assert chrom.half_length == 10
        assert chrom.full_ply_count == 20
        assert chrom.generation == 5

        laminate = chrom.to_laminate()
        assert laminate.is_symmetric()

    def test_random_with_locks(self) -> None:
        locked = {0: Angle.DEG_45, 2: Angle.DEG_90}
        chrom = Chromosome.random(ply_count=8, locked_positions=locked)

        assert chrom.genes[0].angle == Angle.DEG_45
        assert chrom.genes[0].locked
        assert chrom.genes[2].angle == Angle.DEG_90
        assert chrom.genes[2].locked

    def test_hash_consistency(self) -> None:
        genes1 = [Gene(Angle.DEG_45, False, i) for i in range(4)]
        genes2 = [Gene(Angle.DEG_45, False, i) for i in range(4)]

        chrom1 = Chromosome(genes=genes1, full_ply_count=8)
        chrom2 = Chromosome(genes=genes2, full_ply_count=8)

        assert chrom1.get_hash() == chrom2.get_hash()
        assert chrom1 == chrom2


class TestChromosomeFactory:
    def test_factory_creation(self) -> None:
        factory = ChromosomeFactory(ply_count=20)
        chrom = factory.create_random()

        assert chrom.full_ply_count == 20

    def test_factory_from_laminate(self) -> None:
        from src.core.models.laminate import Laminate

        laminate = Laminate.from_angles([45, -45, 0, 90, 90, 0, -45, 45])
        factory = ChromosomeFactory(ply_count=8)

        chrom = factory.create_from_laminate(laminate)

        recreated = chrom.to_laminate()
        assert recreated.angles == laminate.angles
