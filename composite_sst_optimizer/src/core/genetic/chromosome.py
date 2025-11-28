"""
Chromosome encoding for composite laminate optimization.

Uses half-laminate encoding to automatically enforce symmetry.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple, TYPE_CHECKING

import numpy as np

from ..constants import Angle, CellState
from ..models.laminate import Laminate
from ..models.ply import Ply

if TYPE_CHECKING:
    from ..models.user_constraints import UserConstraints


@dataclass
class Gene:
    """
    Single gene representing a ply position.
    
    Attributes:
        angle: The ply angle
        locked: Whether this position is user-locked
        index: Position in chromosome
    """

    angle: Angle
    locked: bool = False
    index: int = 0

    def copy(self) -> Gene:
        """Create a copy of the gene."""
        return Gene(angle=self.angle, locked=self.locked, index=self.index)


@dataclass
class Chromosome:
    """
    Chromosome representing a half-laminate (surface to mid-plane).
    
    The full laminate is obtained by mirroring this half.
    This automatically enforces symmetry.
    
    Attributes:
        genes: List of genes (half-laminate)
        full_ply_count: Total plies in full laminate
        fitness: Cached fitness value
        generation: Generation when this chromosome was created
    """

    genes: List[Gene] = field(default_factory=list)
    full_ply_count: int = 0
    fitness: Optional[float] = None
    generation: int = 0
    _hash: Optional[int] = None

    def __post_init__(self) -> None:
        if self.full_ply_count == 0 and self.genes:
            # Calculate full ply count from genes
            self.full_ply_count = len(self.genes) * 2
            if self.is_odd_ply_count:
                self.full_ply_count -= 1

    @property
    def half_length(self) -> int:
        """Length of half-laminate (chromosome length)."""
        return len(self.genes)

    @property
    def is_odd_ply_count(self) -> bool:
        """Check if full laminate has odd ply count."""
        return self.full_ply_count % 2 == 1

    @property
    def locked_indices(self) -> List[int]:
        """Get indices of locked genes."""
        return [i for i, g in enumerate(self.genes) if g.locked]

    @property
    def free_indices(self) -> List[int]:
        """Get indices of free (modifiable) genes."""
        return [i for i, g in enumerate(self.genes) if not g.locked]

    def get_hash(self) -> int:
        """Get hash for caching (based on angles only)."""
        if self._hash is None:
            self._hash = hash(tuple(g.angle for g in self.genes))
        return self._hash

    def invalidate_cache(self) -> None:
        """Invalidate cached values after modification."""
        self.fitness = None
        self._hash = None

    def to_laminate(self) -> Laminate:
        """
        Convert chromosome to full symmetric laminate.
        
        Returns:
            Full laminate with symmetry enforced
        """
        plies: List[Ply] = []

        # First half (surface to mid-plane)
        for i, gene in enumerate(self.genes):
            state = CellState.LOCKED if gene.locked else CellState.FREE
            plies.append(Ply(angle=gene.angle, index=i, state=state))

        # Second half (mirror, skip center for odd count)
        start_idx = len(self.genes) - 2 if self.is_odd_ply_count else len(self.genes) - 1

        for i in range(start_idx, -1, -1):
            gene = self.genes[i]
            ply_index = len(plies)
            state = CellState.LOCKED if gene.locked else CellState.FREE
            plies.append(Ply(angle=gene.angle, index=ply_index, state=state))

        return Laminate(plies)

    def get_angles(self) -> Tuple[Angle, ...]:
        """Get tuple of angles (for hashing/comparison)."""
        return tuple(g.angle for g in self.genes)

    def copy(self) -> Chromosome:
        """Create a deep copy of this chromosome."""
        new_genes = [g.copy() for g in self.genes]
        return Chromosome(
            genes=new_genes,
            full_ply_count=self.full_ply_count,
            fitness=self.fitness,
            generation=self.generation,
        )

    def set_gene(self, index: int, angle: Angle) -> bool:
        """
        Set gene at index if not locked.
        
        Returns:
            True if successful, False if locked
        """
        if self.genes[index].locked:
            return False

        self.genes[index].angle = angle
        self.invalidate_cache()
        return True

    def swap_genes(self, i: int, j: int) -> bool:
        """
        Swap genes at indices i and j.
        
        Returns:
            True if successful, False if either is locked
        """
        if self.genes[i].locked or self.genes[j].locked:
            return False

        self.genes[i].angle, self.genes[j].angle = self.genes[j].angle, self.genes[i].angle
        self.invalidate_cache()
        return True

    @classmethod
    def from_laminate(cls, laminate: Laminate, generation: int = 0) -> Chromosome:
        """
        Create chromosome from existing laminate.
        
        Takes first half of laminate as genes.
        """
        half_length = (laminate.ply_count + 1) // 2
        genes: List[Gene] = []

        for i in range(half_length):
            ply = laminate[i]
            genes.append(Gene(angle=ply.angle, locked=ply.is_locked, index=i))

        return cls(genes=genes, full_ply_count=laminate.ply_count, generation=generation)

    @classmethod
    def random(
        cls,
        ply_count: int,
        locked_positions: Optional[Dict[int, Angle]] = None,
        target_counts: Optional[Dict[Angle, int]] = None,
        generation: int = 0,
    ) -> Chromosome:
        """
        Create random chromosome satisfying constraints.
        
        Args:
            ply_count: Total plies in full laminate
            locked_positions: {index: angle} for locked positions
            target_counts: {angle: count} for required counts (0 = free)
            generation: Generation number
            
        Returns:
            Random chromosome respecting constraints
        """
        locked = locked_positions or {}
        targets = target_counts or {}

        half_length = (ply_count + 1) // 2
        angle_pool: List[Angle] = []

        for angle, count in targets.items():
            if count > 0:
                half_count = (count + 1) // 2
                angle_pool.extend([angle] * half_count)

        remaining = half_length - len(angle_pool)
        if remaining > 0:
            pairs_needed = remaining // 4
            for _ in range(pairs_needed):
                angle_pool.extend([Angle.DEG_0, Angle.DEG_90, Angle.DEG_45, Angle.DEG_NEG45])

            extra = remaining - (pairs_needed * 4)
            for _ in range(extra):
                angle_choice = np.random.choice([a.value for a in (Angle.DEG_0, Angle.DEG_90)])
                angle_pool.append(Angle(int(angle_choice)))

        np.random.shuffle(angle_pool)

        genes: List[Gene] = []
        pool_idx = 0

        for i in range(half_length):
            if i in locked:
                genes.append(Gene(angle=locked[i], locked=True, index=i))
            else:
                if pool_idx < len(angle_pool):
                    angle = angle_pool[pool_idx]
                    pool_idx += 1
                else:
                    angle_choice = np.random.choice([a.value for a in Angle])
                    angle = Angle(int(angle_choice))
                genes.append(Gene(angle=angle, locked=False, index=i))

        return cls(genes=genes, full_ply_count=ply_count, generation=generation)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Chromosome):
            return False
        return self.get_angles() == other.get_angles()

    def __hash__(self) -> int:
        return self.get_hash()

    def __repr__(self) -> str:
        angles = [g.angle.value for g in self.genes]
        fitness_str = f"{self.fitness:.2f}" if self.fitness is not None else "N/A"
        return f"Chromosome({angles}, fitness={fitness_str})"


class ChromosomeFactory:
    """
    Factory for creating chromosomes with constraints.
    """

    def __init__(self, ply_count: int, user_constraints: Optional["UserConstraints"] = None):
        self.ply_count = ply_count
        self.user_constraints = user_constraints

        self.locked_positions: Dict[int, Angle] = {}
        self.target_counts: Dict[Angle, int] = {}

        if user_constraints:
            self._process_constraints()

    def _process_constraints(self) -> None:
        """Process user constraints for chromosome creation."""
        if not self.user_constraints:
            return

        half_length = (self.ply_count + 1) // 2

        for lock in self.user_constraints.matrix_locks:
            if lock.panel_index == 0:
                if lock.ply_index < half_length:
                    self.locked_positions[lock.ply_index] = lock.angle

        if 0 in self.user_constraints.panel_targets:
            self.target_counts = self.user_constraints.panel_targets[0].copy()

    def create_random(self, generation: int = 0) -> Chromosome:
        """Create random chromosome respecting constraints."""
        return Chromosome.random(
            ply_count=self.ply_count,
            locked_positions=self.locked_positions,
            target_counts=self.target_counts,
            generation=generation,
        )

    def create_from_laminate(self, laminate: Laminate, generation: int = 0) -> Chromosome:
        """Create chromosome from existing laminate."""
        chrom = Chromosome.from_laminate(laminate, generation)

        for idx, angle in self.locked_positions.items():
            if idx < len(chrom.genes):
                chrom.genes[idx].angle = angle
                chrom.genes[idx].locked = True

        return chrom
