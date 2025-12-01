"""
Comprehensive validation framework for composite SST optimizer.

Provides:
- Industry benchmark implementations
- Mathematical verification
- Edge case testing
- Regression testing
- Stress testing
"""
from .benchmarks.materials import (
    MaterialProperties,
    MaterialDatabase,
    IM7_8552,
    AS4_3501_6,
    BENCHMARK_MATERIAL
)

from .benchmarks.horseshoe_18panel import (
    HorseshoeBenchmark,
    HorseshoeValidator,
    PanelLoad,
    PanelGeometry
)

from .benchmarks.le_riche_haftka import (
    LeRicheHaftkaBenchmark,
    LoadCase,
    AnalyticalCLT
)

from .mathematical.symmetry_verify import (
    SymmetryVerifier,
    BalanceVerifier,
    ContiguityVerifier,
    DisorientationVerifier
)

from .edge_cases.ply_count_cases import (
    PlyCountEdgeCases,
    ConstraintBoundaryCases,
    EdgeCaseResult,
    run_edge_case_tests
)

from .regression.deterministic import (
    DeterministicTester,
    RegressionTestSuite,
    StatisticalValidator,
    ReproducibilityResult
)

from .stress.scalability import (
    ScalabilityTester,
    ScalabilityResult,
    MemoryLeakDetector,
    StabilityTester
)

__all__ = [
    # Materials
    "MaterialProperties",
    "MaterialDatabase", 
    "IM7_8552",
    "AS4_3501_6",
    "BENCHMARK_MATERIAL",
    
    # Benchmarks
    "HorseshoeBenchmark",
    "HorseshoeValidator",
    "PanelLoad",
    "PanelGeometry",
    "LeRicheHaftkaBenchmark",
    "LoadCase",
    "AnalyticalCLT",
    
    # Mathematical verification
    "SymmetryVerifier",
    "BalanceVerifier",
    "ContiguityVerifier",
    "DisorientationVerifier",
    
    # Edge cases
    "PlyCountEdgeCases",
    "ConstraintBoundaryCases",
    "EdgeCaseResult",
    "run_edge_case_tests",
    
    # Regression
    "DeterministicTester",
    "RegressionTestSuite",
    "StatisticalValidator",
    "ReproducibilityResult",
    
    # Stress testing
    "ScalabilityTester",
    "ScalabilityResult",
    "MemoryLeakDetector",
    "StabilityTester",
]
