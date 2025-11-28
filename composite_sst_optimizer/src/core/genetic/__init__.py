"""
Genetic Algorithm package for composite laminate optimization.

Features:
- Infinite optimization (never stops until user requests)
- Adaptive strategies for escaping local optima
- Solution caching for performance
- Parallel fitness evaluation
- Multiple selection/crossover/mutation operators
"""
from __future__ import annotations

from .adaptive import AdaptiveAction, AdaptiveState, AdaptiveStrategyManager
from .cache import CachedFitnessEvaluator, SolutionCache
from .chromosome import Chromosome, ChromosomeFactory, Gene
from .optimizer import GenerationResult, GeneticOptimizer, OptimizationProgress, OptimizerState
from .population import EvolutionHistory, Population, PopulationStats

__all__ = [
    "Chromosome",
    "ChromosomeFactory",
    "Gene",
    "Population",
    "PopulationStats",
    "EvolutionHistory",
    "SolutionCache",
    "CachedFitnessEvaluator",
    "AdaptiveStrategyManager",
    "AdaptiveAction",
    "AdaptiveState",
    "GeneticOptimizer",
    "OptimizerState",
    "GenerationResult",
    "OptimizationProgress",
]
