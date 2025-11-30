"""
Composite SST Optimizer - Boeing-grade laminate optimization system.

A professional-grade tool for optimizing Stacking Sequence Tables (SST)
for Carbon Fiber Reinforced Polymer (CFRP) composite structures.

Features:
- 17 aerospace design rules (CMH-17, MIL-HDBK-17F, FAA AC 20-107B)
- Genetic Algorithm with infinite optimization capability
- Multi-panel SST generation with ply drop optimization
- Solution caching and parallel evaluation
- Export to multiple formats (JSON, CSV, Text)

Quick Start:
    from composite_sst_optimizer import CompositeOptimizer
    
    optimizer = CompositeOptimizer()
    optimizer.setup_panels([20, 18, 16, 14, 12])
    
    for progress in optimizer.optimize():
        print(f"Generation {progress.generation}: {progress.best_fitness:.2f}")
        if progress.generation >= 100:
            optimizer.stop()
            break
    
    sst = optimizer.get_best_sst()
    optimizer.export("output.json")
"""

__version__ = "1.0.0"
__author__ = "Composite SST Optimizer Team"

# High-level imports for easy access
from .api.facade import (
    CompositeOptimizer,
    OptimizationMode,
    QuickOptimizer
)

from .core.constants import Angle, RulePriority
from .core.models import Laminate, Panel, PanelSet, SST
from .core.rules import RuleEngine, FitnessCalculator
from .core.genetic import GeneticOptimizer
from .core.sst import SSTGenerator, SSTValidator, SSTExporter

__all__ = [
    # Version
    "__version__",
    
    # High-level API
    "CompositeOptimizer",
    "OptimizationMode",
    "QuickOptimizer",
    
    # Core classes
    "Angle",
    "RulePriority",
    "Laminate",
    "Panel",
    "PanelSet",
    "SST",
    "RuleEngine",
    "FitnessCalculator",
    "GeneticOptimizer",
    "SSTGenerator",
    "SSTValidator",
    "SSTExporter",
]
