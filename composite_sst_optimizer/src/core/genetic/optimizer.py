"""
Main Genetic Algorithm optimizer.

CRITICAL: Implements INFINITE OPTIMIZATION - never stops on its own.
Only user can stop the optimization process.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, Iterator, Optional, TYPE_CHECKING, List

from .adaptive import AdaptiveAction, AdaptiveStrategyManager
from .cache import CachedFitnessEvaluator, SolutionCache
from .chromosome import Chromosome, ChromosomeFactory
from .operators.crossover import CrossoverOperator, create_crossover_operator
from .operators.mutation import MutationOperator, create_mutation_operator
from .operators.selection import SelectionOperator, create_selection_operator
from .population import Population

if TYPE_CHECKING:
    from ..models.optimization_config import GAConfig, OptimizationConfig
    from ..models.user_constraints import UserConstraints
    from ..rules.fitness import FitnessCalculator
    from ..rules.rule_engine import RuleEngine


class OptimizerState(Enum):
    """Current state of optimizer."""

    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    STOPPED = auto()


@dataclass
class GenerationResult:
    """Result of a single generation."""

    generation: int
    best_fitness: float
    average_fitness: float
    worst_fitness: float
    diversity: float
    feasible_count: int
    population_size: int
    best_chromosome: Chromosome
    improvements: int
    time_elapsed: float
    cache_hit_rate: float
    strategy_name: str
    action_taken: Optional[AdaptiveAction] = None

    @property
    def is_new_best(self) -> bool:
        """Check if this generation produced a new best."""
        return self.improvements > 0


@dataclass
class OptimizationProgress:
    """Progress information for UI updates."""

    generation: int
    best_fitness: float
    best_ever_fitness: float
    average_fitness: float
    diversity: float
    feasible_ratio: float
    generations_without_improvement: int
    current_strategy: str
    time_elapsed: float
    evaluations_per_second: float
    cache_hit_rate: float
    estimated_time_remaining: Optional[float] = None


class GeneticOptimizer:
    """
    Genetic Algorithm optimizer with INFINITE optimization capability.
    
    Key Features:
    1. NEVER stops automatically - only user can stop
    2. Adaptive strategies when progress stalls
    3. Solution caching for performance
    4. Real-time progress reporting
    5. Parallel fitness evaluation
    """

    def __init__(
        self,
        config: "OptimizationConfig",
        user_constraints: "UserConstraints",
        rule_engine: "RuleEngine",
        fitness_calculator: "FitnessCalculator",
    ):
        self.config = config
        self.ga_config = config.ga
        self.user_constraints = user_constraints
        self.rule_engine = rule_engine

        self._init_factory()
        self._init_operators()
        self._init_population()
        self._init_cache(fitness_calculator)
        self._init_adaptive()

        self.state = OptimizerState.IDLE
        self._stop_requested = threading.Event()
        self._pause_requested = threading.Event()

        self.generation = 0
        self.start_time: Optional[float] = None
        self.best_ever: Optional[Chromosome] = None
        self.best_ever_generation = 0
        self.total_evaluations = 0

    def _init_factory(self) -> None:
        """Initialize chromosome factory."""
        ply_count = self.user_constraints.panel_set.max_plies
        self.factory = ChromosomeFactory(ply_count, self.user_constraints)

    def _init_operators(self) -> None:
        """Initialize genetic operators."""
        ga = self.ga_config

        self.selector: SelectionOperator = create_selection_operator("tournament", tournament_size=ga.tournament_size)

        self.crossover: CrossoverOperator = create_crossover_operator("two_point", crossover_rate=ga.crossover_rate)

        self.mutator: MutationOperator = create_mutation_operator("composite", mutation_rate=ga.mutation_rate)

    def _init_population(self) -> None:
        """Initialize population."""
        self.population = Population(size=self.ga_config.population_size, factory=self.factory, elite_ratio=self.ga_config.elite_percentage)

    def _init_cache(self, fitness_calculator: "FitnessCalculator") -> None:
        """Initialize caching system."""
        self.cache = SolutionCache(max_size=self.ga_config.cache_size)
        self.evaluator = CachedFitnessEvaluator(fitness_calculator, self.cache)

    def _init_adaptive(self) -> None:
        """Initialize adaptive strategy manager."""
        self.adaptive = AdaptiveStrategyManager(stagnation_threshold=self.ga_config.stagnation_threshold)

    def evolve(self) -> Iterator[GenerationResult]:
        """
        Run infinite optimization loop.
        
        Yields:
            GenerationResult for each generation
        """
        self.state = OptimizerState.RUNNING
        self._stop_requested.clear()
        self.start_time = time.time()

        self.population.initialize()
        self._evaluate_population()

        yield self._create_generation_result(None)

        while not self._stop_requested.is_set():
            while self._pause_requested.is_set():
                time.sleep(0.1)
                if self._stop_requested.is_set():
                    break

            if self._stop_requested.is_set():
                break

            action = self._evolve_generation()

            result = self._create_generation_result(action)
            yield result

            self._update_best_ever()
            self.generation += 1

        self.state = OptimizerState.STOPPED

    def _evolve_generation(self) -> Optional[AdaptiveAction]:
        """Perform one generation of evolution."""
        stats = self.population.get_stats()
        action = self.adaptive.update(stats.best_fitness, stats.diversity, self.generation)

        self._apply_adaptive_action(action)

        elite = self.population.get_elite()
        elite_count = len(elite)

        offspring: List[Chromosome] = []

        while len(offspring) < self.ga_config.population_size - elite_count:
            parent1, parent2 = self.selector.select_pair(self.population)

            child1, child2 = self.crossover.crossover(parent1, parent2)

            child1 = self.mutator.mutate(child1)
            child2 = self.mutator.mutate(child2)

            offspring.extend([child1, child2])

        offspring = offspring[: self.ga_config.population_size - elite_count]

        new_population = [e.copy() for e in elite] + offspring
        self.population.replace_population(new_population)

        self._evaluate_population()

        self.population.generation = self.generation
        self.population.update_history()

        return action

    def _evaluate_population(self) -> None:
        """Evaluate all chromosomes in population."""
        for chrom in self.population:
            if chrom.fitness is None:
                chrom.fitness = self.evaluator.evaluate(chrom, self.generation)
                self.total_evaluations += 1

    def _apply_adaptive_action(self, action: AdaptiveAction) -> None:
        """Apply adaptive strategy changes."""
        changes = self.adaptive.apply_action(action)

        if "mutation_rate" in changes:
            self.mutator.mutation_rate = changes["mutation_rate"]

        if "inject_random" in changes:
            count = changes["inject_random"]
            self.population.inject_random(count)
            self.population.remove_worst(count)

        if "mutate_elite" in changes:
            elite = self.population.get_elite()
            for e in elite:
                self.mutator.mutate(e)

        if "restart_fraction" in changes:
            fraction = changes["restart_fraction"]
            restart_count = int(self.ga_config.population_size * fraction)
            self.population.remove_worst(restart_count)
            self.population.inject_random(restart_count)

        if "temporary_mutation_rate" in changes:
            self.mutator.mutation_rate = changes["temporary_mutation_rate"]

    def _update_best_ever(self) -> None:
        """Update best ever chromosome."""
        current_best = self.population.get_best(1)[0]

        if self.best_ever is None or (current_best.fitness is not None and current_best.fitness > (self.best_ever.fitness or float("-inf"))):
            self.best_ever = current_best.copy()
            self.best_ever_generation = self.generation

    def _create_generation_result(self, action: Optional[AdaptiveAction]) -> GenerationResult:
        """Create generation result for yielding."""
        stats = self.population.get_stats()
        best = self.population.get_best(1)[0]

        elapsed = time.time() - self.start_time if self.start_time else 0

        improvements = 0
        if self.best_ever and best.fitness is not None and best.fitness > (self.best_ever.fitness or float("-inf")):
            improvements = 1

        return GenerationResult(
            generation=self.generation,
            best_fitness=stats.best_fitness,
            average_fitness=stats.average_fitness,
            worst_fitness=stats.worst_fitness,
            diversity=stats.diversity,
            feasible_count=stats.feasible_count,
            population_size=stats.total_count,
            best_chromosome=best.copy(),
            improvements=improvements,
            time_elapsed=elapsed,
            cache_hit_rate=self.cache.hit_rate,
            strategy_name=self.adaptive.get_current_parameters()["strategy_name"],
            action_taken=action,
        )

    def get_progress(self) -> OptimizationProgress:
        """Get current optimization progress for UI."""
        stats = self.population.get_stats()
        adaptive_status = self.adaptive.get_status()

        elapsed = time.time() - self.start_time if self.start_time else 0
        evals_per_sec = self.total_evaluations / elapsed if elapsed > 0 else 0

        return OptimizationProgress(
            generation=self.generation,
            best_fitness=stats.best_fitness,
            best_ever_fitness=self.best_ever.fitness if self.best_ever else 0,
            average_fitness=stats.average_fitness,
            diversity=stats.diversity,
            feasible_ratio=stats.feasible_ratio,
            generations_without_improvement=adaptive_status["generations_stagnant"],
            current_strategy=adaptive_status["current_strategy"],
            time_elapsed=elapsed,
            evaluations_per_second=evals_per_sec,
            cache_hit_rate=self.cache.hit_rate,
        )

    def get_best_solution(self) -> Optional[Chromosome]:
        """Get best solution found so far."""
        return self.best_ever

    def stop(self) -> None:
        """Request optimization to stop."""
        self._stop_requested.set()

    def pause(self) -> None:
        """Pause optimization."""
        self._pause_requested.set()
        self.state = OptimizerState.PAUSED

    def resume(self) -> None:
        """Resume paused optimization."""
        self._pause_requested.clear()
        self.state = OptimizerState.RUNNING

    def is_running(self) -> bool:
        """Check if optimizer is currently running."""
        return self.state == OptimizerState.RUNNING

    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics."""
        elapsed = time.time() - self.start_time if self.start_time else 0

        return {
            "state": self.state.name,
            "generation": self.generation,
            "total_evaluations": self.total_evaluations,
            "time_elapsed": elapsed,
            "evaluations_per_second": self.total_evaluations / elapsed if elapsed > 0 else 0,
            "best_ever_fitness": self.best_ever.fitness if self.best_ever else None,
            "best_ever_generation": self.best_ever_generation,
            "cache_stats": self.cache.get_stats(),
            "adaptive_status": self.adaptive.get_status(),
            "population_stats": self.population.get_stats().__dict__,
        }
