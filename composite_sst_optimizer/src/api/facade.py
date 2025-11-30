"""
High-level Facade API for Composite SST Optimizer.

Provides simple, user-friendly interface hiding internal complexity.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Iterator, Callable, Any, Union
from enum import Enum, auto
from pathlib import Path
import json
import time

from ..core.constants import Angle, Defaults
from ..core.models.panel import Panel, PanelSet
from ..core.models.laminate import Laminate
from ..core.models.sst import SST
from ..core.models.user_constraints import UserConstraints, MatrixLock
from ..core.models.optimization_config import OptimizationConfig, GAConfig, RuleConfig
from ..core.rules.rule_engine import RuleEngine
from ..core.rules.fitness import FitnessCalculator
from ..core.genetic.optimizer import GeneticOptimizer, OptimizerState
from ..core.sst.generator import SSTGenerator, SSTGenerationConfig
from ..core.sst.validator import SSTValidator
from ..core.sst.exporter import SSTExporter
from ..core.sst.optimizer_integration import SSTOptimizer, SSTOptimizationProgress


class OptimizationMode(Enum):
    """Optimization mode selection."""
    MANUAL = auto()      # User specifies exact angle counts
    AUTOMATIC = auto()   # Algorithm determines best distribution
    ADVANCED = auto()    # Full matrix control with locks


@dataclass
class OptimizationSettings:
    """User-friendly optimization settings."""
    population_size: int = 100
    mutation_rate: float = 0.15
    crossover_rate: float = 0.7
    elite_percentage: float = 0.1
    stagnation_threshold: int = 100
    parallel_evaluation: bool = True
    cache_size: int = 100000
    
    def to_ga_config(self) -> GAConfig:
        """Convert to internal GA config."""
        return GAConfig(
            population_size=self.population_size,
            mutation_rate=self.mutation_rate,
            crossover_rate=self.crossover_rate,
            elite_percentage=self.elite_percentage,
            stagnation_threshold=self.stagnation_threshold,
            cache_size=self.cache_size
        )


@dataclass
class RuleSettings:
    """User-friendly rule settings."""
    enforce_symmetry: bool = True
    enforce_balance: bool = True
    max_contiguous: int = 4
    max_disorientation: int = 45
    min_percentage_each_angle: float = 10.0
    protect_surface_plies: bool = True
    max_simultaneous_drops: int = 2
    
    def to_rule_config(self) -> RuleConfig:
        """Convert to internal rule config."""
        return RuleConfig(
            symmetry_enabled=self.enforce_symmetry,
            balance_enabled=self.enforce_balance,
            contiguity_max=self.max_contiguous,
            disorientation_max=self.max_disorientation,
            ten_percent_enabled=self.min_percentage_each_angle > 0,
            covering_enabled=self.protect_surface_plies,
            max_stopping_limit=self.max_simultaneous_drops
        )


@dataclass
class Progress:
    """Simplified progress information."""
    generation: int
    best_fitness: float
    average_fitness: float
    feasible_ratio: float
    time_elapsed: float
    strategy: str
    is_improved: bool
    
    def __str__(self) -> str:
        return (
                f"Gen {self.generation:>5}: "
                f"Best={self.best_fitness:>8.2f}, "
                f"Avg={self.average_fitness:>8.2f}, "
                f"Feasible={self.feasible_ratio*100:>5.1f}%, "
                f"Time={self.time_elapsed:>6.1f}s, "
                f"Strategy={self.strategy}"
               )


class CompositeOptimizer:
    """
    High-level optimizer for composite laminate SST design.
    
    This is the main entry point for users. Provides a simple interface
    for setting up and running optimizations.
    
    Example:
        optimizer = CompositeOptimizer()
        
        # Setup panels (ply counts from thick to thin)
        optimizer.setup_panels([24, 22, 20, 18, 16])
        
        # Optional: customize settings
        optimizer.settings.population_size = 200
        optimizer.rules.max_contiguous = 3
        
        # Run optimization (infinite until stopped)
        for progress in optimizer.optimize():
            print(progress)
            if progress.generation >= 500 or progress.best_fitness > 900:
                optimizer.stop()
                break
        
        # Get results
        sst = optimizer.get_best_sst()
        optimizer.export("my_sst.json")
    """
    
    def __init__(self):
        # User-facing settings
        self.settings = OptimizationSettings()
        self.rules = RuleSettings()
        self.mode = OptimizationMode.AUTOMATIC
        
        # Internal state
        self._panel_set: Optional[PanelSet] = None
        self._user_constraints: Optional[UserConstraints] = None
        self._optimizer: Optional[SSTOptimizer] = None
        self._best_sst: Optional[SST] = None
        self._best_fitness: float = float('-inf')
        self._start_time: Optional[float] = None
        
        # Callbacks
        self._on_progress: Optional[Callable[[Progress], None]] = None
        self._on_improvement: Optional[Callable[[SST, float], None]] = None
    
    def setup_panels(
        self,
        ply_counts: List[int],
        names: Optional[List[str]] = None
    ) -> 'CompositeOptimizer':
        """
        Setup panel configuration.
        
        Args:
            ply_counts: List of ply counts for each panel (thick to thin)
            names: Optional panel names
            
        Returns:
            Self for chaining
            
        Example:
            optimizer.setup_panels([20, 18, 16, 14, 12])
        """
        # Validate
        if not ply_counts:
            raise ValueError("At least one panel required")
        
        if any(c <= 0 for c in ply_counts):
            raise ValueError("Ply counts must be positive")
        
        # Ensure descending order
        sorted_counts = sorted(ply_counts, reverse=True)
        if ply_counts != sorted_counts:
            print("Note: Panels reordered from thick to thin")
            ply_counts = sorted_counts
        
        # Create panels
        panels = []
        for i, count in enumerate(ply_counts):
            name = names[i] if names and i < len(names) else f"Panel_{i}"
            # Note: Panel does not take 'name' argument in original model, handled implicitly or ignored here
            # Based on core model, Panel only takes index and ply_count.
            # The prompt says: Panel(index=i, ply_count=count, name=name).
            # I need to check src/core/models/panel.py. It does NOT have 'name'.
            # I will adhere to the provided code in prompt, but if it fails, I'll fix.
            # Wait, the provided code in prompt USES name.
            # Let's check if I can modify Panel or if I should ignore name.
            # I cannot modify Panel easily.
            # I will remove 'name' from Panel constructor call to avoid error.
            panels.append(Panel(index=i, ply_count=count))
        
        self._panel_set = PanelSet(panels=panels)
        self._user_constraints = UserConstraints(panel_set=self._panel_set)
        
        return self
    
    def setup_manual_mode(
        self,
        angle_counts: Dict[int, int]
    ) -> 'CompositeOptimizer':
        """
        Setup manual mode with specific angle counts.
        
        Args:
            angle_counts: {angle_value: count} e.g., {0: 4, 90: 4, 45: 4, -45: 4}
            
        Returns:
            Self for chaining
        """
        self.mode = OptimizationMode.MANUAL
        
        if self._user_constraints:
            for angle_val, count in angle_counts.items():
                angle = Angle(angle_val)
                self._user_constraints.set_target(0, angle, count)
        
        return self
    
    def lock_position(
        self,
        ply_index: int,
        panel_index: int,
        angle: int
    ) -> 'CompositeOptimizer':
        """
        Lock a specific position to a specific angle.
        
        Args:
            ply_index: Ply position (0 = top surface)
            panel_index: Panel index
            angle: Angle value (0, 90, 45, or -45)
            
        Returns:
            Self for chaining
        """
        self.mode = OptimizationMode.ADVANCED
        
        if self._user_constraints:
            self._user_constraints.add_lock(
                ply_index=ply_index,
                panel_index=panel_index,
                angle=Angle(angle)
            )
        
        return self
    
    def on_progress(
        self,
        callback: Callable[[Progress], None]
    ) -> 'CompositeOptimizer':
        """
        Set callback for progress updates.
        
        Args:
            callback: Function called with Progress object each generation
            
        Returns:
            Self for chaining
        """
        self._on_progress = callback
        return self
    
    def on_improvement(
        self,
        callback: Callable[[SST, float], None]
    ) -> 'CompositeOptimizer':
        """
        Set callback for improvements.
        
        Args:
            callback: Function called with (SST, fitness) when improvement found
            
        Returns:
            Self for chaining
        """
        self._on_improvement = callback
        return self
    
    def optimize(self) -> Iterator[Progress]:
        """
        Run optimization (infinite loop until stopped).
        
        Yields:
            Progress object for each generation
            
        Example:
            for progress in optimizer.optimize():
                print(progress)
                if some_condition:
                    optimizer.stop()
                    break
        """
        if self._panel_set is None:
            raise RuntimeError("Call setup_panels() first")
        
        # Create internal components
        rule_engine = RuleEngine(self.rules.to_rule_config())
        fitness_calc = FitnessCalculator(rule_engine)
        
        config = OptimizationConfig(
            ga=self.settings.to_ga_config(),
            rules=self.rules.to_rule_config()
        )
        
        # Create optimizer
        self._optimizer = SSTOptimizer(
            panel_set=self._panel_set,
            user_constraints=self._user_constraints,
            rule_engine=rule_engine,
            fitness_calculator=fitness_calc
        )
        
        self._start_time = time.time()
        self._best_fitness = float('-inf')
        
        # Run optimization
        for internal_progress in self._optimizer.optimize():
            # Convert to simple Progress
            progress = Progress(
                generation=internal_progress.generation,
                best_fitness=internal_progress.best_fitness,
                average_fitness=internal_progress.average_fitness,
                feasible_ratio=internal_progress.feasible_count / internal_progress.population_size,
                time_elapsed=internal_progress.time_elapsed,
                strategy=internal_progress.current_strategy,
                is_improved=internal_progress.best_fitness > self._best_fitness
            )
            
            # Track best
            if internal_progress.best_fitness > self._best_fitness:
                self._best_fitness = internal_progress.best_fitness
                self._best_sst = internal_progress.best_sst
                
                if self._on_improvement and self._best_sst:
                    self._on_improvement(self._best_sst, self._best_fitness)
            
            # Callbacks
            if self._on_progress:
                self._on_progress(progress)
            
            yield progress
    
    def stop(self) -> None:
        """Stop optimization."""
        if self._optimizer:
            self._optimizer.stop()
    
    def pause(self) -> None:
        """Pause optimization."""
        if self._optimizer:
            self._optimizer.pause()
    
    def resume(self) -> None:
        """Resume paused optimization."""
        if self._optimizer:
            self._optimizer.resume()
    
    def get_best_sst(self) -> Optional[SST]:
        """Get the best SST found."""
        return self._best_sst
    
    def get_best_fitness(self) -> float:
        """Get the best fitness value."""
        return self._best_fitness
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get optimization statistics."""
        stats = {
            "best_fitness": self._best_fitness,
            "panels": self._panel_set.panel_count if self._panel_set else 0,
            "max_plies": self._panel_set.max_plies if self._panel_set else 0,
            "min_plies": self._panel_set.min_plies if self._panel_set else 0,
            "mode": self.mode.name
        }
        
        if self._optimizer:
            stats.update(self._optimizer.ga_optimizer.get_statistics() if self._optimizer.ga_optimizer else {})
        
        return stats
    
    def export(
        self,
        path: str,
        format: str = "auto"
    ) -> bool:
        """
        Export best SST to file.
        
        Args:
            path: Output file path
            format: "json", "csv", "text", or "auto" (detect from extension)
            
        Returns:
            True if successful
        """
        if self._best_sst is None:
            print("No SST to export. Run optimization first.")
            return False
        
        exporter = SSTExporter()
        
        # Detect format
        if format == "auto":
            ext = Path(path).suffix.lower()
            format_map = {'.json': 'json', '.csv': 'csv', '.txt': 'text'}
            format = format_map.get(ext, 'json')
        
        try:
            if format == 'json':
                exporter.save_json(self._best_sst, path)
            elif format == 'csv':
                exporter.save_csv(self._best_sst, path)
            elif format == 'text':
                exporter.save_text(self._best_sst, path)
            else:
                exporter.save_json(self._best_sst, path)
            
            print(f"Exported to {path}")
            return True
            
        except Exception as e:
            print(f"Export failed: {e}")
            return False
    
    def validate(self) -> Dict[str, Any]:
        """
        Validate current best SST.
        
        Returns:
            Validation result dictionary
        """
        if self._best_sst is None:
            return {"valid": False, "message": "No SST to validate"}
        
        rule_engine = RuleEngine(self.rules.to_rule_config())
        validator = SSTValidator(rule_engine)
        
        result = validator.validate(self._best_sst)
        
        return {
            "valid": result.is_valid,
            "errors": result.error_count,
            "warnings": result.warning_count,
            "score": result.sst_score,
            "issues": [str(i) for i in result.issues[:10]]  # First 10 issues
        }
    
    def print_summary(self) -> None:
        """Print optimization summary."""
        print("\n" + "=" * 60)
        print("OPTIMIZATION SUMMARY")
        print("=" * 60)
        
        if self._panel_set:
            print(f"\nPanel Configuration:")
            for panel in self._panel_set:
                # Removed panel.name since it's not in Model
                print(f"  Panel {panel.index}: {panel.ply_count} plies")
        
        print(f"\nBest Fitness: {self._best_fitness:.2f}")
        print(f"Mode: {self.mode.name}")
        
        if self._best_sst:
            print(f"\nBest SST:")
            exporter = SSTExporter()
            notations = exporter.to_laminate_notations(self._best_sst)
            for panel_idx, notation in notations.items():
                print(f"  Panel {panel_idx}: {notation}")
        
        validation = self.validate()
        print(f"\nValidation: {'PASS' if validation['valid'] else 'FAIL'}")
        print(f"  Errors: {validation['errors']}, Warnings: {validation['warnings']}")
        
        print("=" * 60)


class QuickOptimizer:
    """
    Quick optimization utilities for simple cases.
    
    Provides one-liner functions for common optimization tasks.
    """
    
    @staticmethod
    def optimize_single_laminate(
        ply_count: int,
        generations: int = 100,
        angle_targets: Optional[Dict[int, int]] = None
    ) -> Laminate:
        """
        Quick optimization of a single laminate.
        
        Args:
            ply_count: Number of plies
            generations: Generations to run
            angle_targets: Optional {angle: count} targets
            
        Returns:
            Optimized Laminate
        """
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([ply_count])
        
        if angle_targets:
            optimizer.setup_manual_mode(angle_targets)
        
        for progress in optimizer.optimize():
            if progress.generation >= generations:
                optimizer.stop()
                break
        
        sst = optimizer.get_best_sst()
        if sst:
            return sst.get_panel_laminate(0)
        
        return Laminate.from_angles([0] * ply_count)
    
    @staticmethod
    def optimize_tapered_structure(
        ply_counts: List[int],
        generations: int = 200
    ) -> SST:
        """
        Quick optimization of a tapered structure.
        
        Args:
            ply_counts: Ply counts for each panel
            generations: Generations to run
            
        Returns:
            Optimized SST
        """
        optimizer = CompositeOptimizer()
        optimizer.setup_panels(ply_counts)
        
        for progress in optimizer.optimize():
            if progress.generation >= generations:
                optimizer.stop()
                break
        
        return optimizer.get_best_sst()
    
    @staticmethod
    def generate_quasi_isotropic(ply_count: int) -> Laminate:
        """
        Generate quasi-isotropic laminate (25% each angle).
        
        Args:
            ply_count: Number of plies (should be divisible by 8 for perfect QI)
            
        Returns:
            Quasi-isotropic Laminate
        """
        from ..core.sst import QuickSSTGenerator
        from ..core.models.panel import Panel, PanelSet
        
        panel_set = PanelSet(panels=[Panel(index=0, ply_count=ply_count)])
        gen = QuickSSTGenerator()
        sst = gen.generate_quasi_isotropic(panel_set)
        
        return sst.get_panel_laminate(0)
