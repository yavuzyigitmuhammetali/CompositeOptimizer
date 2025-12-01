"""
Bridge between existing optimizer and high-performance modules.

Provides seamless integration without breaking existing code.
"""
from enum import Enum
from typing import Optional, Dict, Any
import numpy as np

from ..genetic.optimizer_fast import FastGeneticOptimizer
from ..genetic.config import GeneticConfig
from ..performance.fitness_fast import FastFitnessCalculator
from ..performance.numba_kernels import warm_up_jit


class IntegrationMode(Enum):
    """Integration mode for optimizer."""
    LEGACY = "legacy"        # Original Python implementation
    FAST = "fast"            # Numba + vectorized
    HYBRID = "hybrid"        # Numba constraints, Python operators
    AUTO = "auto"            # Automatic selection based on problem size


class OptimizerBridge:
    """
    Bridge to seamlessly use fast optimizer with existing API.
    
    This class provides backward compatibility while enabling
    high-performance optimization.
    
    Example:
        # Drop-in replacement for existing optimizer
        bridge = OptimizerBridge(mode=IntegrationMode.FAST)
        bridge.setup_panels([20, 18, 16, 14, 12])
        
        for progress in bridge.optimize():
            print(progress)
            if progress.generation >= 500:
                bridge.stop()
                break
    """
    
    def __init__(
        self,
        mode: IntegrationMode = IntegrationMode.AUTO,
        config: Optional[GeneticConfig] = None
    ):
        """
        Initialize bridge.
        
        Args:
            mode: Integration mode
            config: GA configuration
        """
        self.mode = mode
        self.config = config or GeneticConfig()
        
        self._optimizer: Optional[FastGeneticOptimizer] = None
        self._ply_counts: Optional[list] = None
        
        # Determine actual mode
        self._actual_mode = self._determine_mode()
    
    def _determine_mode(self) -> IntegrationMode:
        """Determine actual mode based on AUTO setting."""
        if self.mode != IntegrationMode.AUTO:
            return self.mode
        
        # AUTO: Use FAST for most cases
        try:
            warm_up_jit()
            return IntegrationMode.FAST
        except Exception:
            return IntegrationMode.LEGACY
    
    def setup_panels(self, ply_counts: list) -> None:
        """
        Setup panel configuration.
        
        Args:
            ply_counts: List of ply counts per panel
        """
        self._ply_counts = ply_counts
        
        # Create appropriate optimizer
        if self._actual_mode == IntegrationMode.FAST:
            self._optimizer = FastGeneticOptimizer(
                config=self.config,
                use_cache=True,
                use_numba=True,
                use_vectorized=True
            )
        elif self._actual_mode == IntegrationMode.HYBRID:
            self._optimizer = FastGeneticOptimizer(
                config=self.config,
                use_cache=True,
                use_numba=True,
                use_vectorized=False  # Slow operators
            )
        else:
            # LEGACY mode - still use FastGeneticOptimizer but with all slow
            self._optimizer = FastGeneticOptimizer(
                config=self.config,
                use_cache=False,
                use_numba=True,  # Still use Numba
                use_vectorized=False
            )
        
        self._optimizer.warm_up()
        self._optimizer.initialize_population(ply_counts)
    
    def optimize(self):
        """Run optimization. Yields progress."""
        if self._optimizer is None:
            raise RuntimeError("Call setup_panels() first")
        
        yield from self._optimizer.optimize()
    
    def stop(self) -> None:
        """Stop optimization."""
        if self._optimizer:
            self._optimizer.stop()
    
    def pause(self) -> None:
        """Pause optimization."""
        if self._optimizer:
            self._optimizer.pause()
    
    def resume(self) -> None:
        """Resume optimization."""
        if self._optimizer:
            self._optimizer.resume()
    
    def get_best_solution(self):
        """Get best solution."""
        if self._optimizer:
            return self._optimizer.get_best_solution()
        return None
    
    def get_best_fitness(self) -> float:
        """Get best fitness."""
        if self._optimizer:
            return self._optimizer.get_best_fitness()
        return float('-inf')
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics."""
        if self._optimizer:
            stats = self._optimizer.get_performance_stats()
            return {
                "mode": self._actual_mode.value,
                "evaluations": stats.total_evaluations,
                "time": stats.total_time,
                "throughput": stats.evaluations_per_second,
                "cache_hit_rate": stats.cache_hit_rate
            }
        return {}
