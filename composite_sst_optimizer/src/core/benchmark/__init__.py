"""
Benchmark module for composite SST optimizer validation.
"""
from .horseshoe_problem import HorseshoeProblem, HorseshoeSolution, PanelDefinition
from .runner import (
    BenchmarkRunner,
    BenchmarkConfig,
    BenchmarkResults,
    TrialResult,
    run_quick_benchmark,
    run_full_benchmark
)
from .statistical_analysis import (
    StatisticalSummary,
    compute_statistics,
    compare_to_target,
    convergence_analysis,
    reliability_analysis
)
from .quick_benchmark import (
    quick_single_panel_test,
    quick_multi_panel_test,
    run_all_quick_tests
)

__all__ = [
    # Problem definition
    "HorseshoeProblem",
    "HorseshoeSolution",
    "PanelDefinition",
    
    # Runner
    "BenchmarkRunner",
    "BenchmarkConfig",
    "BenchmarkResults",
    "TrialResult",
    "run_quick_benchmark",
    "run_full_benchmark",
    
    # Analysis
    "StatisticalSummary",
    "compute_statistics",
    "compare_to_target",
    "convergence_analysis",
    "reliability_analysis",
    
    # Quick tests
    "quick_single_panel_test",
    "quick_multi_panel_test",
    "run_all_quick_tests",
]
