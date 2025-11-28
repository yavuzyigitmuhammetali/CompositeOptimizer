"""
Main SST Generator - orchestrates SST creation.

Combines all SST components into a complete generation pipeline.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from ..constants import Defaults
from ..models.sst import SST
from .blending import BlendingOptimizer, BlendingResult, BlendingValidator
from .builder import IncrementalSSTBuilder, SSTBuilder
from .drop_sequence import DropSequence, DropSequencer, DropStrategy

if TYPE_CHECKING:
    from ..genetic.chromosome import Chromosome
    from ..models.laminate import Laminate
    from ..models.panel import PanelSet
    from ..models.user_constraints import UserConstraints


@dataclass
class SSTGenerationConfig:
    """Configuration for SST generation."""

    drop_strategy: DropStrategy = DropStrategy.LEAF_IN
    max_simultaneous_drops: int = Defaults.MAX_SIMULTANEOUS_DROPS
    protected_surface_plies: int = 1
    bridge_interval: int = Defaults.INTERNAL_CONTINUITY_INTERVAL
    validate_blending: bool = True
    auto_repair: bool = True


@dataclass
class SSTGenerationResult:
    """Result of SST generation."""

    sst: Optional[SST]
    success: bool
    blending_result: Optional[BlendingResult] = None
    generation_time: float = 0.0
    messages: List[str] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        """Check if errors exist."""
        if self.blending_result:
            return self.blending_result.error_count > 0
        return not self.success


class SSTGenerator:
    """
    Main generator for creating complete SSTs.
    
    Orchestrates:
    1. Guide laminate handling
    2. Drop sequence creation
    3. SST construction
    4. Blending validation
    5. Error handling and repair
    """

    def __init__(self, config: Optional[SSTGenerationConfig] = None):
        self.config = config or SSTGenerationConfig()

        self.sequencer = DropSequencer(
            strategy=self.config.drop_strategy,
            max_simultaneous_drops=self.config.max_simultaneous_drops,
            protected_surface_plies=self.config.protected_surface_plies,
            bridge_interval=self.config.bridge_interval,
        )
        self.builder = SSTBuilder()
        self.validator = BlendingValidator()
        self.optimizer = BlendingOptimizer(self.validator)

    def generate(self, guide_laminate: "Laminate", panel_set: "PanelSet", user_constraints: Optional["UserConstraints"] = None) -> SSTGenerationResult:
        """
        Generate complete SST from guide laminate.
        """
        start_time = time.time()
        messages: List[str] = []

        compat_result = self.validator.validate_guide_compatibility(guide_laminate, panel_set)

        if not compat_result.is_valid:
            return SSTGenerationResult(
                sst=None,
                success=False,
                blending_result=compat_result,
                generation_time=time.time() - start_time,
                messages=[str(i) for i in compat_result.issues],
            )

        drop_sequence = self.sequencer.create_drop_sequence(guide_laminate, panel_set)
        messages.append(f"Created drop sequence with {drop_sequence.total_drops} drops")

        sst = self.builder.build(guide_laminate, panel_set, drop_sequence)
        messages.append("Built SST matrix")

        if self.config.validate_blending:
            blend_result = self.validator.validate_sst(sst)

            if not blend_result.is_valid and self.config.auto_repair:
                sst, repair_messages = self._attempt_repair(sst, blend_result)
                messages.extend(repair_messages)
                blend_result = self.validator.validate_sst(sst)
        else:
            blend_result = None

        generation_time = time.time() - start_time
        messages.append(f"Generation completed in {generation_time:.3f}s")

        success = blend_result is None or blend_result.is_valid

        return SSTGenerationResult(
            sst=sst,
            success=success,
            blending_result=blend_result,
            generation_time=generation_time,
            messages=messages,
        )

    def generate_from_chromosome(self, chromosome: "Chromosome", panel_set: "PanelSet") -> SSTGenerationResult:
        """Generate SST from GA chromosome."""
        guide_laminate = chromosome.to_laminate()
        return self.generate(guide_laminate, panel_set)

    def _attempt_repair(self, sst: SST, blend_result: BlendingResult) -> tuple[SST, List[str]]:
        """Attempt to repair blending issues."""
        messages: List[str] = []

        for issue in blend_result.issues:
            if issue.issue_type == "discontinuity":
                messages.append(f"Cannot auto-repair discontinuity at ply {issue.ply_index}")
            elif issue.issue_type == "angle_change":
                messages.append(f"Cannot auto-repair angle change at ply {issue.ply_index}")

        return sst, messages

    def set_drop_strategy(self, strategy: DropStrategy) -> None:
        """Update drop strategy."""
        self.config.drop_strategy = strategy
        self.sequencer.strategy = strategy


class MultiObjectiveSSTGenerator(SSTGenerator):
    """
    SST Generator that considers multiple objectives.
    
    Balances:
    - Rule satisfaction
    - Manufacturing complexity
    - Structural performance
    """

    def __init__(self, config: Optional[SSTGenerationConfig] = None, rule_engine=None):
        super().__init__(config)
        self.rule_engine = rule_engine

    def generate_optimized(self, guide_laminate: "Laminate", panel_set: "PanelSet", iterations: int = 10) -> SSTGenerationResult:
        """
        Generate SST with optimization over multiple drop sequences.
        """
        best_result: Optional[SSTGenerationResult] = None
        best_score = float("-inf")

        strategies = [DropStrategy.LEAF_IN, DropStrategy.LEAF_OUT, DropStrategy.BALANCED, DropStrategy.OPTIMIZED]

        for strategy in strategies:
            self.set_drop_strategy(strategy)

            result = self.generate(guide_laminate, panel_set)

            if result.success:
                score = self._evaluate_sst(result.sst)

                if score > best_score:
                    best_score = score
                    best_result = result

        return best_result or result

    def _evaluate_sst(self, sst: SST) -> float:
        """Evaluate SST quality."""
        score = 0.0

        if self.rule_engine:
            for panel_idx in range(sst.cols):
                laminate = sst.get_panel_laminate(panel_idx)
                eval_result = self.rule_engine.evaluate_laminate(laminate)
                score += eval_result.score

        return score / sst.cols
