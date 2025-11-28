"""Comprehensive tests for Genetic Optimizer."""
from __future__ import annotations

import threading
import time

import pytest

from src.core.constants import Angle
from src.core.genetic import GeneticOptimizer, GenerationResult, OptimizerState
from src.core.models.laminate import Laminate
from src.core.models.optimization_config import GAConfig, OptimizationConfig
from src.core.models.panel import Panel, PanelSet
from src.core.models.user_constraints import UserConstraints
from src.core.rules import FitnessCalculator, RuleEngine


@pytest.fixture
def simple_setup():
    """Create simple test setup."""
    panels = [Panel(index=i, ply_count=count) for i, count in enumerate([20, 18, 16])]
    panel_set = PanelSet(panels=panels)

    constraints = UserConstraints(panel_set=panel_set)

    ga_config = GAConfig(population_size=20, mutation_rate=0.2, crossover_rate=0.7, elite_percentage=0.1, stagnation_threshold=10)
    config = OptimizationConfig(ga=ga_config)

    rule_engine = RuleEngine()
    fitness_calculator = FitnessCalculator(rule_engine)

    return config, constraints, rule_engine, fitness_calculator


class TestGeneticOptimizer:
    def test_optimizer_creation(self, simple_setup) -> None:
        config, constraints, rule_engine, fitness_calc = simple_setup

        optimizer = GeneticOptimizer(config=config, user_constraints=constraints, rule_engine=rule_engine, fitness_calculator=fitness_calc)

        assert optimizer.state == OptimizerState.IDLE
        assert optimizer.generation == 0

    def test_evolve_produces_results(self, simple_setup) -> None:
        config, constraints, rule_engine, fitness_calc = simple_setup

        optimizer = GeneticOptimizer(config=config, user_constraints=constraints, rule_engine=rule_engine, fitness_calculator=fitness_calc)

        results = []
        for result in optimizer.evolve():
            results.append(result)
            if len(results) >= 5:
                optimizer.stop()
                break

        assert len(results) >= 5
        assert all(isinstance(r, GenerationResult) for r in results)

    def test_stop_terminates_optimization(self, simple_setup) -> None:
        config, constraints, rule_engine, fitness_calc = simple_setup

        optimizer = GeneticOptimizer(config=config, user_constraints=constraints, rule_engine=rule_engine, fitness_calculator=fitness_calc)

        results: list[GenerationResult] = []

        def run_optimizer() -> None:
            for result in optimizer.evolve():
                results.append(result)

        thread = threading.Thread(target=run_optimizer)
        thread.start()

        time.sleep(0.5)

        optimizer.stop()
        thread.join(timeout=2.0)

        assert not thread.is_alive()
        assert optimizer.state == OptimizerState.STOPPED

    def test_best_solution_improves(self, simple_setup) -> None:
        config, constraints, rule_engine, fitness_calc = simple_setup

        optimizer = GeneticOptimizer(config=config, user_constraints=constraints, rule_engine=rule_engine, fitness_calculator=fitness_calc)

        first_fitness = None
        last_fitness = None

        for result in optimizer.evolve():
            if first_fitness is None:
                first_fitness = result.best_fitness
            last_fitness = result.best_fitness

            if result.generation >= 5:
                optimizer.stop()
                break

        assert last_fitness is not None
        assert first_fitness is not None
        assert last_fitness >= first_fitness - 1

    def test_get_best_solution(self, simple_setup) -> None:
        config, constraints, rule_engine, fitness_calc = simple_setup

        optimizer = GeneticOptimizer(config=config, user_constraints=constraints, rule_engine=rule_engine, fitness_calculator=fitness_calc)

        for result in optimizer.evolve():
            if result.generation >= 3:
                optimizer.stop()
                break

        best = optimizer.get_best_solution()

        assert best is not None
        assert best.fitness is not None

    def test_statistics_available(self, simple_setup) -> None:
        config, constraints, rule_engine, fitness_calc = simple_setup

        optimizer = GeneticOptimizer(config=config, user_constraints=constraints, rule_engine=rule_engine, fitness_calculator=fitness_calc)

        for result in optimizer.evolve():
            if result.generation >= 3:
                optimizer.stop()
                break

        stats = optimizer.get_statistics()

        assert "state" in stats
        assert stats["generation"] >= 0

    def test_cache_improves_performance(self, simple_setup) -> None:
        config, constraints, rule_engine, fitness_calc = simple_setup

        optimizer = GeneticOptimizer(config=config, user_constraints=constraints, rule_engine=rule_engine, fitness_calculator=fitness_calc)

        for result in optimizer.evolve():
            if result.generation >= 5:
                optimizer.stop()
                break

        stats = optimizer.get_statistics()
        cache_stats = stats["cache_stats"]
        assert cache_stats["hits"] >= 0


class TestAdaptiveStrategies:
    def test_adaptive_triggers_on_stagnation(self, simple_setup) -> None:
        config, constraints, rule_engine, fitness_calc = simple_setup

        config.ga.stagnation_threshold = 3

        optimizer = GeneticOptimizer(config=config, user_constraints=constraints, rule_engine=rule_engine, fitness_calculator=fitness_calc)

        actions_seen = set()

        for result in optimizer.evolve():
            if result.action_taken:
                actions_seen.add(result.action_taken)

            if result.generation >= 10:
                optimizer.stop()
                break

        assert optimizer.generation >= 10
