"""
Adaptive strategy system for infinite optimization.

Automatically adjusts GA parameters when progress stalls.
NEVER STOPS - always finds a new strategy to try.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, List, Optional


class AdaptiveAction(Enum):
    """Actions the adaptive system can take."""

    CONTINUE = auto()
    INCREASE_MUTATION = auto()
    DECREASE_MUTATION = auto()
    CHANGE_CROSSOVER = auto()
    INJECT_DIVERSITY = auto()
    ELITE_SHAKE = auto()
    POPULATION_RESTART = auto()
    HYPERMUTATION = auto()
    ISLAND_MIGRATION = auto()
    FOCUS_SEARCH = auto()
    CHANGE_SELECTION = auto()


@dataclass
class AdaptiveState:
    """Current state of adaptive system."""

    current_strategy: int = 0
    generations_in_strategy: int = 0
    mutation_rate: float = 0.1
    crossover_rate: float = 0.7
    selection_pressure: float = 2.0
    last_improvement_generation: int = 0
    strategies_tried: List[int] = field(default_factory=list)
    action_history: List[AdaptiveAction] = field(default_factory=list)


class AdaptiveStrategyManager:
    """
    Manages adaptive strategies for infinite optimization.
    
    Key principle: NEVER give up. When stagnation is detected,
    change strategy and continue searching.
    """

    STRATEGIES = [
        {
            "name": "normal",
            "mutation_rate": 0.10,
            "crossover_rate": 0.70,
            "selection_pressure": 2.0,
            "description": "Standard evolution",
        },
        {
            "name": "explorative",
            "mutation_rate": 0.25,
            "crossover_rate": 0.50,
            "selection_pressure": 1.5,
            "description": "High exploration",
        },
        {
            "name": "exploitative",
            "mutation_rate": 0.05,
            "crossover_rate": 0.90,
            "selection_pressure": 2.5,
            "description": "High exploitation",
        },
        {
            "name": "diverse",
            "mutation_rate": 0.40,
            "crossover_rate": 0.30,
            "selection_pressure": 1.2,
            "description": "Maximum diversity",
        },
        {
            "name": "focused",
            "mutation_rate": 0.03,
            "crossover_rate": 0.95,
            "selection_pressure": 3.0,
            "description": "Intensive local search",
        },
    ]

    def __init__(self, stagnation_threshold: int = 100, strategy_patience: int = 200, diversity_threshold: float = 0.3):
        """
        Args:
            stagnation_threshold: Generations without improvement before action
            strategy_patience: Generations to try a strategy before switching
            diversity_threshold: Minimum diversity before injection
        """
        self.stagnation_threshold = stagnation_threshold
        self.strategy_patience = strategy_patience
        self.diversity_threshold = diversity_threshold

        self.state = AdaptiveState()
        self.best_fitness_ever = float("-inf")
        self.generation = 0

    def update(self, current_best: float, population_diversity: float, generation: int) -> AdaptiveAction:
        """
        Update adaptive system and get recommended action.
        
        Args:
            current_best: Best fitness in current population
            population_diversity: Current diversity (0-1)
            generation: Current generation number
            
        Returns:
            Recommended action to take
        """
        self.generation = generation

        if current_best > self.best_fitness_ever:
            self.best_fitness_ever = current_best
            self.state.last_improvement_generation = generation
            self.state.generations_in_strategy = 0

        generations_stagnant = generation - self.state.last_improvement_generation
        self.state.generations_in_strategy += 1

        if population_diversity < self.diversity_threshold:
            action = AdaptiveAction.INJECT_DIVERSITY
        else:
            action = self._determine_action(generations_stagnant, population_diversity)

        self.state.action_history.append(action)

        return action

    def _determine_action(self, generations_stagnant: int, diversity: float) -> AdaptiveAction:
        """Determine best action based on current state."""

        if diversity < self.diversity_threshold:
            return AdaptiveAction.INJECT_DIVERSITY

        if generations_stagnant < self.stagnation_threshold:
            return AdaptiveAction.CONTINUE

        if self.state.generations_in_strategy >= self.strategy_patience:
            self._advance_strategy()
            return AdaptiveAction.CONTINUE

        stagnation_level = generations_stagnant // self.stagnation_threshold

        actions_by_level = [
            AdaptiveAction.INCREASE_MUTATION,
            AdaptiveAction.INJECT_DIVERSITY,
            AdaptiveAction.ELITE_SHAKE,
            AdaptiveAction.CHANGE_CROSSOVER,
            AdaptiveAction.HYPERMUTATION,
            AdaptiveAction.POPULATION_RESTART,
            AdaptiveAction.CHANGE_SELECTION,
            AdaptiveAction.ISLAND_MIGRATION,
        ]

        level_idx = stagnation_level % len(actions_by_level)

        return actions_by_level[level_idx]

    def _advance_strategy(self) -> None:
        """Move to next strategy in cycle."""
        self.state.strategies_tried.append(self.state.current_strategy)
        self.state.current_strategy = (self.state.current_strategy + 1) % len(self.STRATEGIES)
        self.state.generations_in_strategy = 0

    def get_current_parameters(self) -> Dict[str, Any]:
        """Get current strategy parameters."""
        strategy = self.STRATEGIES[self.state.current_strategy]

        return {
            "mutation_rate": self.state.mutation_rate or strategy["mutation_rate"],
            "crossover_rate": self.state.crossover_rate or strategy["crossover_rate"],
            "selection_pressure": self.state.selection_pressure or strategy["selection_pressure"],
            "strategy_name": strategy["name"],
            "strategy_description": strategy["description"],
        }

    def apply_action(self, action: AdaptiveAction) -> Dict[str, Any]:
        """
        Get parameter changes for an action.
        
        Returns:
            Dictionary of parameter changes to apply
        """
        changes: Dict[str, Any] = {}

        if action == AdaptiveAction.INCREASE_MUTATION:
            self.state.mutation_rate = min(0.5, self.state.mutation_rate * 1.5)
            changes["mutation_rate"] = self.state.mutation_rate

        elif action == AdaptiveAction.DECREASE_MUTATION:
            self.state.mutation_rate = max(0.01, self.state.mutation_rate * 0.7)
            changes["mutation_rate"] = self.state.mutation_rate

        elif action == AdaptiveAction.INJECT_DIVERSITY:
            changes["inject_random"] = int(0.2 * 100)

        elif action == AdaptiveAction.ELITE_SHAKE:
            changes["mutate_elite"] = True

        elif action == AdaptiveAction.POPULATION_RESTART:
            changes["restart_fraction"] = 0.5

        elif action == AdaptiveAction.HYPERMUTATION:
            changes["temporary_mutation_rate"] = 0.8
            changes["hypermutation_generations"] = 10

        elif action == AdaptiveAction.CHANGE_SELECTION:
            self.state.selection_pressure = 3.0 - self.state.selection_pressure + 1.0
            changes["selection_pressure"] = self.state.selection_pressure

        elif action == AdaptiveAction.FOCUS_SEARCH:
            changes["focus_on_best"] = True
            changes["focused_population_fraction"] = 0.3

        return changes

    def get_status(self) -> Dict[str, Any]:
        """Get current adaptive system status."""
        strategy = self.STRATEGIES[self.state.current_strategy]

        return {
            "current_strategy": strategy["name"],
            "strategy_description": strategy["description"],
            "generations_in_strategy": self.state.generations_in_strategy,
            "best_fitness_ever": self.best_fitness_ever,
            "last_improvement": self.state.last_improvement_generation,
            "generations_stagnant": self.generation - self.state.last_improvement_generation,
            "strategies_tried_count": len(self.state.strategies_tried),
            "total_actions": len(self.state.action_history),
        }

    def reset(self) -> None:
        """Reset adaptive system state."""
        self.state = AdaptiveState()
        self.best_fitness_ever = float("-inf")
        self.generation = 0
