"""Configuration models."""
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class GeneticConfig:
    """Configuration for genetic algorithm."""
    population_size: int = 100
    tournament_size: int = 3
    crossover_rate: float = 0.7
    mutation_rate: float = 0.1
    elite_ratio: float = 0.1
    elite_percentage: float = 0.1  # Alias for elite_ratio
    stagnation_threshold: int = 100
    cache_size: int = 100000
    
    # Constraint settings
    max_contiguous: int = 4
    max_disorientation: int = 45
    min_angle_percent: float = 0.1
    enforce_symmetry: bool = True
    enforce_balance: bool = True
    
    def __post_init__(self):
        if hasattr(self, 'elite_percentage'):
            self.elite_ratio = self.elite_percentage
