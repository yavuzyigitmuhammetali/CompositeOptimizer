"""
Statistical analysis tools for benchmark results.
"""
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import numpy as np
from scipy import stats


@dataclass
class StatisticalSummary:
    """Comprehensive statistical summary."""
    n: int
    mean: float
    std: float
    median: float
    min: float
    max: float
    q25: float
    q75: float
    iqr: float
    ci_95_lower: float
    ci_95_upper: float
    
    def __str__(self) -> str:
        return (
            f"N={self.n}\n"
            f"Mean: {self.mean:.3f} ± {self.std:.3f}\n"
            f"Median: {self.median:.3f}\n"
            f"Range: [{self.min:.3f}, {self.max:.3f}]\n"
            f"IQR: [{self.q25:.3f}, {self.q75:.3f}]\n"
            f"95% CI: [{self.ci_95_lower:.3f}, {self.ci_95_upper:.3f}]"
        )


def compute_statistics(values: List[float]) -> StatisticalSummary:
    """Compute comprehensive statistics for a list of values."""
    arr = np.array(values)
    n = len(arr)
    
    mean = np.mean(arr)
    std = np.std(arr, ddof=1)  # Sample std
    
    # Confidence interval (t-distribution for small samples)
    ci = stats.t.interval(0.95, n-1, loc=mean, scale=std/np.sqrt(n))
    
    return StatisticalSummary(
        n=n,
        mean=mean,
        std=std,
        median=np.median(arr),
        min=np.min(arr),
        max=np.max(arr),
        q25=np.percentile(arr, 25),
        q75=np.percentile(arr, 75),
        iqr=np.percentile(arr, 75) - np.percentile(arr, 25),
        ci_95_lower=ci[0],
        ci_95_upper=ci[1]
    )


def compare_to_target(
    values: List[float],
    target: float,
    tolerance_percent: float = 5.0
) -> Dict:
    """
    Compare results to a target value.
    
    Returns analysis of how well results match target.
    """
    arr = np.array(values)
    
    # Within tolerance
    lower = target * (1 - tolerance_percent / 100)
    upper = target * (1 + tolerance_percent / 100)
    
    within_tolerance = np.sum((arr >= lower) & (arr <= upper))
    below_target = np.sum(arr < target)
    above_target = np.sum(arr > target)
    
    # Deviations
    deviations = (arr - target) / target * 100
    
    return {
        "target": target,
        "tolerance_percent": tolerance_percent,
        "n_total": len(arr),
        "n_within_tolerance": int(within_tolerance),
        "success_rate": within_tolerance / len(arr),
        "n_below_target": int(below_target),
        "n_above_target": int(above_target),
        "mean_deviation_percent": np.mean(deviations),
        "best_deviation_percent": np.min(deviations),
        "worst_deviation_percent": np.max(deviations)
    }


def convergence_analysis(
    fitness_histories: List[List[float]],
    target_fitness: float
) -> Dict:
    """
    Analyze convergence behavior across multiple runs.
    """
    generations_to_target = []
    final_fitness = []
    
    for history in fitness_histories:
        final_fitness.append(history[-1] if history else 0)
        
        # Find first generation reaching target
        reached = None
        for gen, fit in enumerate(history):
            if fit >= target_fitness:
                reached = gen
                break
        
        if reached is not None:
            generations_to_target.append(reached)
    
    return {
        "n_runs": len(fitness_histories),
        "n_converged": len(generations_to_target),
        "convergence_rate": len(generations_to_target) / len(fitness_histories),
        "mean_generations_to_target": np.mean(generations_to_target) if generations_to_target else None,
        "std_generations": np.std(generations_to_target) if generations_to_target else None,
        "mean_final_fitness": np.mean(final_fitness),
        "best_final_fitness": np.max(final_fitness)
    }


def reliability_analysis(
    masses: List[float],
    target: float = 28.63,
    thresholds: List[float] = [1, 2, 5, 10]
) -> Dict:
    """
    Analyze reliability at different tolerance thresholds.
    """
    arr = np.array(masses)
    
    results = {}
    for threshold in thresholds:
        upper = target * (1 + threshold / 100)
        count = np.sum(arr <= upper)
        results[f"within_{threshold}%"] = count / len(arr)
    
    return results
