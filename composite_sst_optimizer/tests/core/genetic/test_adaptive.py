from __future__ import annotations

from src.core.genetic.adaptive import AdaptiveAction, AdaptiveStrategyManager


def test_adaptive_continue_on_improvement() -> None:
    manager = AdaptiveStrategyManager(stagnation_threshold=5)
    action = manager.update(current_best=10.0, population_diversity=0.5, generation=1)
    assert action == AdaptiveAction.CONTINUE


def test_adaptive_injects_on_low_diversity() -> None:
    manager = AdaptiveStrategyManager(stagnation_threshold=1, diversity_threshold=0.5)
    manager.state.last_improvement_generation = 0
    action = manager.update(current_best=-1.0, population_diversity=0.1, generation=2)
    assert action == AdaptiveAction.INJECT_DIVERSITY


def test_adaptive_cycles_actions() -> None:
    manager = AdaptiveStrategyManager(stagnation_threshold=1)
    manager.state.last_improvement_generation = 0
    actions = []
    for gen in range(1, 5):
        action = manager.update(current_best=-1.0, population_diversity=0.9, generation=gen)
        actions.append(action)
    assert len(actions) >= 4
