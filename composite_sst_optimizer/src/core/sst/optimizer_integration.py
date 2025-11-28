"""
Integration between SST Generator and Genetic Algorithm.

Provides seamless SST optimization using GA.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Iterator, List, Optional, TYPE_CHECKING

from ..models.sst import SST
from .drop_sequence import DropSequencer, DropStrategy
from .generator import SSTGenerationConfig, SSTGenerationResult, SSTGenerator
from .validator import SSTValidator

if TYPE_CHECKING:
    from ..genetic.chromosome import Chromosome
    from ..genetic.optimizer import GenerationResult, GeneticOptimizer
    from ..models.panel import PanelSet
    from ..models.user_constraints import UserConstraints
    from ..rules.fitness import FitnessCalculator
    from ..rules.rule_engine import RuleEngine


@dataclass
class SSTOptimizationResult:
    """Result of SST optimization."""

    sst: Optional[SST]
    chromosome: Optional["Chromosome"]
    fitness: float
    generation: int
    time_elapsed: float
    is_feasible: bool
    messages: List[str] = field(default_factory=list)


@dataclass
class SSTOptimizationProgress:
    """Progress information during SST optimization."""

    generation: int
    best_fitness: float
    best_ever_fitness: float
    average_fitness: float
    feasible_count: int
    population_size: int
    time_elapsed: float
    current_strategy: str
    best_sst: Optional[SST] = None


class SSTOptimizer:
    """
    High-level SST optimizer using Genetic Algorithm.
    
    Integrates GA for guide laminate optimization with SST generation.
    """

    def __init__(
        self,
        panel_set: "PanelSet",
        user_constraints: "UserConstraints",
        rule_engine: "RuleEngine",
        fitness_calculator: "FitnessCalculator",
        config: Optional[SSTGenerationConfig] = None,
    ):
        self.panel_set = panel_set
        self.user_constraints = user_constraints
        self.rule_engine = rule_engine
        self.fitness_calculator = fitness_calculator
        self.sst_config = config or SSTGenerationConfig()

        self.generator = SSTGenerator(self.sst_config)
        self.validator = SSTValidator(rule_engine)
        self.drop_sequencer = DropSequencer(
            strategy=self.sst_config.drop_strategy,
            max_simultaneous_drops=self.sst_config.max_simultaneous_drops,
            protected_surface_plies=self.sst_config.protected_surface_plies,
        )

        self.ga_optimizer: Optional[GeneticOptimizer] = None

        self.best_sst: Optional[SST] = None
        self.best_chromosome: Optional["Chromosome"] = None
        self.best_fitness: float = float("-inf")
        self.best_generation: int = 0

    def optimize(self, on_progress: Optional[Callable[[SSTOptimizationProgress], None]] = None) -> Iterator[SSTOptimizationProgress]:
        """
        Run SST optimization (infinite loop until stopped).
        
        Yields SSTOptimizationProgress each generation.
        """
        from ..genetic.optimizer import GeneticOptimizer
        from ..models.optimization_config import OptimizationConfig

        sst_fitness_calc = self._create_sst_fitness_calculator()

        config = OptimizationConfig()
        self.ga_optimizer = GeneticOptimizer(
            config=config,
            user_constraints=self.user_constraints,
            rule_engine=self.rule_engine,
            fitness_calculator=sst_fitness_calc,
        )

        start_time = time.time()

        for ga_result in self.ga_optimizer.evolve():
            best_chrom = ga_result.best_chromosome
            sst_result = self.generator.generate_from_chromosome(best_chrom, self.panel_set)

            if ga_result.best_fitness > self.best_fitness:
                self.best_fitness = ga_result.best_fitness
                self.best_chromosome = best_chrom.copy()
                self.best_generation = ga_result.generation

                if sst_result.success:
                    self.best_sst = sst_result.sst

            progress = SSTOptimizationProgress(
                generation=ga_result.generation,
                best_fitness=ga_result.best_fitness,
                best_ever_fitness=self.best_fitness,
                average_fitness=ga_result.average_fitness,
                feasible_count=ga_result.feasible_count,
                population_size=ga_result.population_size,
                time_elapsed=time.time() - start_time,
                current_strategy=ga_result.strategy_name,
                best_sst=self.best_sst,
            )

            if on_progress:
                on_progress(progress)

            yield progress

    def _create_sst_fitness_calculator(self) -> "FitnessCalculator":
        """
        Create fitness calculator that considers complete SST.
        
        Currently returns base calculator; extension point for full SST scoring.
        """
        return self.fitness_calculator

    def stop(self) -> None:
        """Stop optimization."""
        if self.ga_optimizer:
            self.ga_optimizer.stop()

    def pause(self) -> None:
        """Pause optimization."""
        if self.ga_optimizer:
            self.ga_optimizer.pause()

    def resume(self) -> None:
        """Resume optimization."""
        if self.ga_optimizer:
            self.ga_optimizer.resume()

    def get_best_sst(self) -> Optional[SST]:
        """Get best SST found so far."""
        return self.best_sst

    def get_result(self) -> SSTOptimizationResult:
        """Get final optimization result."""
        return SSTOptimizationResult(
            sst=self.best_sst,
            chromosome=self.best_chromosome,
            fitness=self.best_fitness,
            generation=self.best_generation,
            time_elapsed=0,
            is_feasible=self.best_sst is not None,
            messages=[],
        )


class QuickSSTGenerator:
    """
    Quick SST generation without full GA optimization.
    
    Useful for:
    - Initial population seeding
    - Quick previews
    - Simple cases
    """

    def __init__(self, rule_engine: Optional["RuleEngine"] = None):
        self.rule_engine = rule_engine
        self.generator = SSTGenerator()

    def generate_random(self, panel_set: "PanelSet", constraints: Optional["UserConstraints"] = None) -> SST:
        """Generate random valid SST."""
        from ..genetic.chromosome import ChromosomeFactory

        factory = ChromosomeFactory(panel_set.max_plies, constraints)
        chromosome = factory.create_random()

        result = self.generator.generate_from_chromosome(chromosome, panel_set)

        return result.sst

    def generate_quasi_isotropic(self, panel_set: "PanelSet") -> SST:
        """Generate quasi-isotropic SST (25% each angle)."""
        from ..constants import Angle
        from ..models.laminate import Laminate

        n = panel_set.max_plies
        quarter = n // 4

        angles: List[int] = []
        for _ in range(quarter):
            angles.extend([0, 45, 90, -45])

        angles = angles[:n]
        while len(angles) < n:
            angles.append(0)

        half = n // 2
        for i in range(half):
            angles[n - 1 - i] = angles[i]

        guide_laminate = Laminate.from_angles(angles)

        result = self.generator.generate(guide_laminate, panel_set)

        return result.sst
