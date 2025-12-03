"""Configuration models."""
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class GeneticConfig:
    """Configuration for genetic algorithm."""
    population_size: int = 80
    tournament_size: int = 3
    crossover_rate: float = 1.0
    mutation_rate: float = 0.02
    elite_ratio: float = 0.025
    elite_percentage: float = 0.025  # Alias for elite_ratio
    elitism_count: int = 2
    stagnation_threshold: int = 100
    stagnation_limit: int = 30
    max_generations: int = 150
    n_restarts: int = 4
    cache_size: int = 100000
    
    # Mutation operator weights
    permutation_weight: float = 0.40
    block_swap_weight: float = 0.20
    angle_change_weight: float = 0.30
    random_weight: float = 0.10
    
    # Constraint settings
    max_contiguous: int = 4
    max_disorientation: int = 45
    min_angle_percent: float = 0.1
    enforce_symmetry: bool = True
    enforce_balance: bool = True
    
    def __post_init__(self):
        # Keep alias in sync while respecting caller-specified ratio
        self.elite_percentage = self.elite_ratio
        
        if self.elitism_count and self.population_size:
            min_ratio = self.elitism_count / float(self.population_size)
            if min_ratio > self.elite_ratio:
                self.elite_ratio = min_ratio
                self.elite_percentage = self.elite_ratio
