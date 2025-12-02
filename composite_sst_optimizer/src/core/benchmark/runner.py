"""
Main Benchmark Runner.

Executes optimization trials and collects results.
"""
from typing import List, Dict, Optional, Callable, Any
from dataclasses import dataclass, field
import numpy as np
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path

from .horseshoe_problem import HorseshoeProblem, HorseshoeSolution
from ..genetic.optimizer_fast import FastGeneticOptimizer
from ..genetic.config import GeneticConfig
from ..performance.numba_kernels import warm_up_jit


@dataclass
class BenchmarkConfig:
    """Configuration for benchmark run."""
    n_runs: int = 30
    max_generations: int = 500
    population_size: int = 100
    target_mass: float = 28.63  # kg
    tolerance_percent: float = 5.0
    
    # Early stopping
    stop_on_target: bool = True
    stagnation_limit: int = 100
    
    # Parallel execution
    parallel: bool = False
    n_workers: int = 4
    
    # Reporting
    verbose: bool = True
    save_results: bool = True
    output_dir: str = "benchmark_results"


@dataclass
class TrialResult:
    """Result of a single optimization trial."""
    run_id: int
    seed: int
    best_mass: float
    best_fitness: float
    generations: int
    time_seconds: float
    converged: bool
    is_valid: bool
    final_ply_counts: Dict[int, int]
    
    # Detailed tracking
    fitness_history: List[float] = field(default_factory=list)
    mass_history: List[float] = field(default_factory=list)


@dataclass
class BenchmarkResults:
    """Aggregated results from benchmark run."""
    config: BenchmarkConfig
    trials: List[TrialResult]
    
    # Statistics
    best_mass: float = 0.0
    worst_mass: float = 0.0
    mean_mass: float = 0.0
    std_mass: float = 0.0
    median_mass: float = 0.0
    
    success_count: int = 0
    success_rate: float = 0.0
    
    mean_generations: float = 0.0
    mean_time: float = 0.0
    total_time: float = 0.0
    
    def compute_statistics(self) -> None:
        """Compute all statistics from trials."""
        if not self.trials:
            return
        
        valid_trials = [t for t in self.trials if t.is_valid]
        masses = [t.best_mass for t in valid_trials]
        
        if masses:
            self.best_mass = min(masses)
            self.worst_mass = max(masses)
            self.mean_mass = np.mean(masses)
            self.std_mass = np.std(masses)
            self.median_mass = np.median(masses)
        
        # Success rate (within tolerance)
        target = self.config.target_mass
        tolerance = self.config.tolerance_percent / 100
        successes = [t for t in valid_trials 
                    if t.best_mass <= target * (1 + tolerance)]
        
        self.success_count = len(successes)
        self.success_rate = len(successes) / len(self.trials) if self.trials else 0
        
        # Timing
        self.mean_generations = np.mean([t.generations for t in self.trials])
        self.mean_time = np.mean([t.time_seconds for t in self.trials])
        self.total_time = sum(t.time_seconds for t in self.trials)
    
    def summary(self) -> str:
        """Generate summary report."""
        return f"""
{'='*60}
BENCHMARK RESULTS SUMMARY
{'='*60}

Configuration:
  Runs: {self.config.n_runs}
  Max Generations: {self.config.max_generations}
  Population Size: {self.config.population_size}
  Target Mass: {self.config.target_mass:.2f} kg (±{self.config.tolerance_percent}%)

Results:
  Best Mass:    {self.best_mass:.2f} kg
  Worst Mass:   {self.worst_mass:.2f} kg
  Mean Mass:    {self.mean_mass:.2f} kg ± {self.std_mass:.2f}
  Median Mass:  {self.median_mass:.2f} kg

Success Rate:
  Successful Runs: {self.success_count}/{self.config.n_runs} ({self.success_rate:.1%})
  
Performance:
  Mean Generations: {self.mean_generations:.0f}
  Mean Time/Run: {self.mean_time:.1f}s
  Total Time: {self.total_time:.1f}s

Comparison to Best Known (28.63 kg):
  Best Found: {(self.best_mass - 28.63) / 28.63 * 100:+.2f}%
  Mean Found: {(self.mean_mass - 28.63) / 28.63 * 100:+.2f}%

{'='*60}
"""


class BenchmarkRunner:
    """
    Main benchmark runner for the 18-panel horseshoe problem.
    
    This class orchestrates:
    - Multiple independent optimization runs
    - Statistical analysis of results
    - Comparison to known best solutions
    - Report generation
    
    Usage:
        runner = BenchmarkRunner()
        results = runner.run(config)
        print(results.summary())
    """
    
    def __init__(self, problem: Optional[HorseshoeProblem] = None):
        """
        Initialize runner.
        
        Args:
            problem: Horseshoe problem definition (creates default if None)
        """
        self.problem = problem or HorseshoeProblem()
        self._warmed_up = False
    
    def warm_up(self) -> None:
        """Warm up JIT compilation."""
        if not self._warmed_up:
            warm_up_jit()
            self._warmed_up = True
    
    def run(
        self,
        config: Optional[BenchmarkConfig] = None,
        progress_callback: Optional[Callable] = None
    ) -> BenchmarkResults:
        """
        Run complete benchmark.
        
        Args:
            config: Benchmark configuration
            progress_callback: Called after each trial with (run_id, trial_result)
            
        Returns:
            BenchmarkResults with all trials and statistics
        """
        config = config or BenchmarkConfig()
        
        self.warm_up()
        
        if config.verbose:
            print(f"Starting {config.n_runs} benchmark runs...")
            print(f"Target: {config.target_mass:.2f} kg (±{config.tolerance_percent}%)")
            print()
        
        trials = []
        
        for run_id in range(config.n_runs):
            seed = 1000 + run_id
            
            if config.verbose:
                print(f"Run {run_id + 1}/{config.n_runs} (seed={seed})...", end=" ", flush=True)
            
            trial = self._run_single_trial(run_id, seed, config)
            trials.append(trial)
            
            if config.verbose:
                status = "✓" if trial.is_valid else "✗"
                print(f"{status} Mass={trial.best_mass:.2f}kg, Gen={trial.generations}, Time={trial.time_seconds:.1f}s")
            
            if progress_callback:
                progress_callback(run_id, trial)
        
        # Create results
        results = BenchmarkResults(config=config, trials=trials)
        results.compute_statistics()
        
        if config.save_results:
            self._save_results(results, config)
        
        return results
    
    def _run_single_trial(
        self,
        run_id: int,
        seed: int,
        config: BenchmarkConfig
    ) -> TrialResult:
        """Run a single optimization trial using REAL SST optimization."""
        np.random.seed(seed)
        
        from ..sst.sst_optimizer import SSTOptimizer
        
        # Build panels dict from problem
        panels = {}
        
        # Get OPTIMIZED ply counts based on buckling (fallback to initial)
        if hasattr(self.problem, "get_optimized_ply_counts"):
            initial_plies = self.problem.get_optimized_ply_counts(safety_factor=1.30)
        else:
            initial_plies = self.problem.get_initial_ply_counts()
        
        for panel_id, panel_def in self.problem.get_panels().items():
            panels[panel_id] = {
                "ply_count": initial_plies[panel_id],
                "area": panel_def.area,
                "Nx": panel_def.Nx,
                "Ny": panel_def.Ny,
                "a": panel_def.length,
                "b": panel_def.width,
                "min_plies": panel_def.min_plies,
                "max_plies": panel_def.max_plies,
            }
        
        # Get adjacency
        adjacency = {k: set(v) for k, v in self.problem.get_adjacency().items()}
        
        # Create SST optimizer
        ga_config = GeneticConfig(
            population_size=config.population_size,
            mutation_rate=0.15,
            crossover_rate=0.8,
            elite_ratio=0.1
        )
        
        optimizer = SSTOptimizer(
            material=self.problem.material,
            ga_config=ga_config
        )
        
        # Track progress
        fitness_history = []
        mass_history = []
        best_fitness = float('-inf')
        stagnation = 0
        
        start_time = time.perf_counter()
        
        for progress in optimizer.optimize(panels, adjacency, config.max_generations):
            fitness_history.append(progress.best_fitness)
            mass_history.append(progress.current_mass)
            
            # Check improvement
            if progress.best_fitness > best_fitness + 0.1:
                best_fitness = progress.best_fitness
                stagnation = 0
            else:
                stagnation += 1
            
            # Stopping conditions
            if progress.generation >= config.max_generations:
                optimizer.stop()
                continue
            
            if stagnation >= config.stagnation_limit:
                optimizer.stop()
                continue
        
        elapsed = time.perf_counter() - start_time
        
        # Get result
        result = optimizer.get_result()
        
        if result is not None:
            mass = result.total_mass
            is_valid = result.is_feasible and result.is_blended
            final_ply_counts = {
                pid: p.ply_count for pid, p in result.panels.items()
            }
            fitness = result.fitness
            generations = result.generations
            
            # Debug visibility for validity breakdown
            print(f"DEBUG: mass={mass:.2f}, feasible={result.is_feasible}, blended={result.is_blended}")
            if not result.is_feasible:
                print(f"  Rule violations: {result.rule_violations[:3]}")
            if not result.is_blended:
                print(f"  Blending violations: {result.blending_violations[:3]}")
        else:
            mass = self.problem.calculate_mass(initial_plies)
            is_valid = False
            final_ply_counts = initial_plies
            fitness = best_fitness
            generations = len(fitness_history)
        
        return TrialResult(
            run_id=int(run_id),
            seed=int(seed),
            best_mass=float(mass),
            best_fitness=float(fitness),
            generations=int(generations),
            time_seconds=float(elapsed),
            converged=bool(stagnation < config.stagnation_limit),
            is_valid=bool(is_valid),
            final_ply_counts=final_ply_counts,
            fitness_history=fitness_history,
            mass_history=mass_history
        )
    
    def _save_results(self, results: BenchmarkResults, config: BenchmarkConfig) -> None:
        """Save results to file."""
        output_dir = Path(config.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = output_dir / f"benchmark_{timestamp}.json"
        
        data = {
            "config": {
                "n_runs": config.n_runs,
                "max_generations": config.max_generations,
                "population_size": config.population_size,
                "target_mass": config.target_mass
            },
            "summary": {
                "best_mass": results.best_mass,
                "mean_mass": results.mean_mass,
                "std_mass": results.std_mass,
                "success_rate": results.success_rate,
                "total_time": results.total_time
            },
            "trials": [
                {
                    "run_id": int(t.run_id),
                    "seed": int(t.seed),
                    "best_mass": float(t.best_mass),
                    "best_fitness": float(t.best_fitness),
                    "generations": int(t.generations),
                    "time_seconds": float(t.time_seconds),
                    "is_valid": bool(t.is_valid)
                }
                for t in results.trials
            ]
        }
        
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"\nResults saved to: {filename}")


def run_quick_benchmark(
    n_runs: int = 5,
    max_generations: int = 100,
    verbose: bool = True
) -> BenchmarkResults:
    """
    Quick benchmark for verification.
    
    Use this to quickly test the system works before full benchmark.
    """
    config = BenchmarkConfig(
        n_runs=n_runs,
        max_generations=max_generations,
        population_size=50,
        verbose=verbose,
        save_results=False
    )
    
    runner = BenchmarkRunner()
    return runner.run(config)


def run_full_benchmark(
    n_runs: int = 30,
    max_generations: int = 500,
    verbose: bool = True
) -> BenchmarkResults:
    """
    Full statistical benchmark (30 runs).
    
    This is the definitive benchmark for validation.
    """
    config = BenchmarkConfig(
        n_runs=n_runs,
        max_generations=max_generations,
        population_size=100,
        verbose=verbose,
        save_results=True
    )
    
    runner = BenchmarkRunner()
    return runner.run(config)
