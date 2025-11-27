"""
Optimization configuration model.

Contains all parameters for the Genetic Algorithm and rule settings.
NO UPPER LIMITS on parameters - user has full control.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from enum import Enum, auto

from ..constants import Defaults, PenaltyWeights


class SelectionMethod(Enum):
    """Selection methods for GA."""

    TOURNAMENT = auto()
    ROULETTE = auto()
    RANK = auto()


class CrossoverMethod(Enum):
    """Crossover methods for GA."""

    SINGLE_POINT = auto()
    TWO_POINT = auto()
    UNIFORM = auto()
    SYMMETRIC = auto()  # Preserves symmetry


class MutationMethod(Enum):
    """Mutation methods for GA."""

    SWAP = auto()
    INSERT = auto()
    ANGLE_CHANGE = auto()
    STACK_SWAP = auto()  # Swap 2-3 ply groups


@dataclass
class GAConfig:
    """
    Genetic Algorithm configuration.
    
    NO UPPER LIMITS - algorithm runs until user stops.
    Parameters are fully adjustable.
    """

    # Core parameters (NO LIMITS)
    population_size: int = Defaults.POPULATION_SIZE
    mutation_rate: float = Defaults.MUTATION_RATE
    crossover_rate: float = Defaults.CROSSOVER_RATE
    elite_percentage: float = Defaults.ELITE_PERCENTAGE

    # Selection
    selection_method: SelectionMethod = SelectionMethod.TOURNAMENT
    tournament_size: int = Defaults.TOURNAMENT_SIZE

    # Operators
    crossover_method: CrossoverMethod = CrossoverMethod.TWO_POINT
    mutation_method: MutationMethod = MutationMethod.SWAP

    # Adaptive strategy
    enable_adaptive: bool = True
    stagnation_threshold: int = Defaults.STAGNATION_THRESHOLD

    # Performance
    use_cache: bool = True
    cache_size: int = Defaults.MAX_CACHE_SIZE
    use_parallel: bool = True
    num_workers: Optional[int] = None  # None = auto-detect

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.population_size < 2:
            raise ValueError("Population size must be at least 2")
        if not 0 <= self.mutation_rate <= 1:
            raise ValueError("Mutation rate must be between 0 and 1")
        if not 0 <= self.crossover_rate <= 1:
            raise ValueError("Crossover rate must be between 0 and 1")
        if not 0 <= self.elite_percentage <= 1:
            raise ValueError("Elite percentage must be between 0 and 1")

    @property
    def elite_count(self) -> int:
        """Calculate number of elite individuals to preserve."""
        return max(1, int(self.population_size * self.elite_percentage))


@dataclass
class RuleConfig:
    """
    Rule configuration - which rules are enabled and their parameters.
    """

    # Hard constraints (on/off)
    symmetry_enabled: bool = True
    balance_enabled: bool = True
    continuity_enabled: bool = True

    # Soft constraints (on/off + parameters)
    contiguity_enabled: bool = True
    contiguity_max: int = Defaults.MAX_CONTIGUITY

    disorientation_enabled: bool = True
    disorientation_max: int = Defaults.MAX_DISORIENTATION

    damtol_enabled: bool = True

    ten_percent_enabled: bool = True
    ten_percent_min: float = Defaults.MIN_PERCENTAGE_PER_ANGLE

    covering_enabled: bool = True
    covering_plies: int = 1  # How many outer plies to protect

    max_stopping_enabled: bool = True
    max_stopping_limit: int = Defaults.MAX_SIMULTANEOUS_DROPS

    delta_n_enabled: bool = True
    delta_n_max: int = Defaults.MAX_DELTA_N

    internal_continuity_enabled: bool = True
    internal_continuity_interval: int = Defaults.INTERNAL_CONTINUITY_INTERVAL

    staggering_enabled: bool = True
    grouping_enabled: bool = True
    leaf_in_enabled: bool = True

    # Custom penalty weights (optional override)
    custom_weights: Dict[str, float] = field(default_factory=dict)

    def get_weight(self, rule_name: str) -> float:
        """Get penalty weight for a rule (custom or default)."""
        if rule_name in self.custom_weights:
            return self.custom_weights[rule_name]
        return getattr(PenaltyWeights, rule_name.upper(), 0.0)


@dataclass
class OptimizationConfig:
    """
    Complete optimization configuration.
    
    Combines GA settings and rule settings.
    """

    ga: GAConfig = field(default_factory=GAConfig)
    rules: RuleConfig = field(default_factory=RuleConfig)

    # Runtime options
    save_history: bool = True  # Save best of each generation
    history_interval: int = 10  # Save every N generations

    def validate(self) -> List[str]:
        """Validate entire configuration."""
        errors = []

        # GA validation already done in GAConfig.__post_init__

        # Rule consistency checks
        if self.rules.contiguity_max < 1:
            errors.append("Contiguity max must be at least 1")

        if self.rules.disorientation_max < 0 or self.rules.disorientation_max > 90:
            errors.append("Disorientation max must be between 0 and 90")

        if not 0 < self.rules.ten_percent_min <= 0.25:
            errors.append("Ten percent min should be between 0 and 0.25")

        return errors
