"""Progress tracking."""
from dataclasses import dataclass

@dataclass
class OptimizationProgress:
    """Progress information for optimization."""
    generation: int
    best_fitness: float
    average_fitness: float
    worst_fitness: float = 0.0
    feasible_ratio: float = 0.0
    diversity: float = 0.0
    time_elapsed: float = 0.0
    evaluations: int = 0
    cache_hit_rate: float = 0.0
    evaluations_per_second: float = 0.0
    
    def __str__(self) -> str:
        return (
            f"Gen {self.generation}: Best={self.best_fitness:.2f}, "
            f"Avg={self.average_fitness:.2f}, "
            f"Feasible={self.feasible_ratio:.1%}, "
            f"Speed={self.evaluations_per_second:,.0f}/s"
        )
