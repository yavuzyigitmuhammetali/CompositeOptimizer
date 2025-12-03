"""
Feasibility-first fitness helpers.

Implements Deb-style constraint handling where any feasible
solution outranks all infeasible ones.
"""
from typing import Dict, List

INFEASIBLE_PENALTY = 1e6


def calculate_fitness_feasibility_first(
    mass: float,
    is_feasible: bool,
    constraint_violations: Dict[str, float],
    buckling_factor: float = 1.0
) -> float:
    """
    Feasibility-first fitness function.
    
    Rules (from Deb's constraint handling):
    1. Any feasible solution is better than any infeasible solution
    2. Among feasible solutions, lower mass wins
    3. Among infeasible solutions, fewer violations wins
    
    This prevents "light but weak" infeasible designs from dominating.
    
    Returns:
        A cost value (lower is better). Convert to score as needed.
    """
    if is_feasible:
        # Feasible: fitness = mass with small buckling bonus
        # Buckling bonus acts as tie-breaker for equal mass designs
        buckling_bonus = 0.01 * max(0, buckling_factor - 1.0)
        fitness = mass - buckling_bonus
    else:
        # Infeasible: fitness = large penalty + violation magnitude
        total_violation = sum(constraint_violations.values())
        fitness = INFEASIBLE_PENALTY + total_violation * 1000 + mass
    
    return fitness


def rank_population_feasibility_first(population: List, fitness_values: List[float], feasibility: List[bool]) -> List[int]:
    """
    Rank population using feasibility-first rules.
    
    Returns indices sorted by rank (best first).
    """
    # Separate feasible and infeasible
    feasible_idx = [(i, fitness_values[i]) for i, f in enumerate(feasibility) if f]
    infeasible_idx = [(i, fitness_values[i]) for i, f in enumerate(feasibility) if not f]
    
    # Sort each group by fitness (lower is better)
    feasible_sorted = sorted(feasible_idx, key=lambda x: x[1])
    infeasible_sorted = sorted(infeasible_idx, key=lambda x: x[1])
    
    # Feasible always comes first
    ranked_indices = [i for i, _ in feasible_sorted] + [i for i, _ in infeasible_sorted]
    
    return ranked_indices
