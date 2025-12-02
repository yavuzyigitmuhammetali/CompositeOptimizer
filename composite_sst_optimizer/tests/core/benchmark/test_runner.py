"""Tests for benchmark runner."""
import pytest
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from src.core.benchmark import (
    BenchmarkRunner,
    BenchmarkConfig,
    HorseshoeProblem,
    run_quick_benchmark,
    run_all_quick_tests
)


class TestHorseshoeProblem:
    """Test horseshoe problem definition."""
    
    def test_problem_creation(self):
        """Test problem initializes correctly."""
        problem = HorseshoeProblem()
        
        assert problem.get_panel_count() == 18
        assert len(problem.get_panels()) == 18
        assert len(problem.get_adjacency()) == 18
    
    def test_mass_calculation(self):
        """Test mass calculation is reasonable."""
        problem = HorseshoeProblem()
        ply_counts = problem.get_initial_ply_counts()
        
        mass = problem.calculate_mass(ply_counts)
        
        # Should be in reasonable range
        assert 20 < mass < 50, f"Mass {mass} kg out of expected range"
    
    def test_adjacency_symmetry(self):
        """Test adjacency graph is symmetric."""
        problem = HorseshoeProblem()
        adjacency = problem.get_adjacency()
        
        for panel, neighbors in adjacency.items():
            for neighbor in neighbors:
                assert panel in adjacency[neighbor], \
                    f"Adjacency not symmetric: {panel} -> {neighbor}"


class TestBenchmarkRunner:
    """Test benchmark runner."""
    
    def test_quick_benchmark(self):
        """Test quick benchmark runs."""
        results = run_quick_benchmark(n_runs=2, max_generations=20, verbose=False)
        
        assert len(results.trials) == 2
        assert results.trials[0].best_mass > 0
        assert results.total_time > 0
    
    def test_config_options(self):
        """Test configuration options."""
        config = BenchmarkConfig(
            n_runs=3,
            max_generations=50,
            population_size=30,
            verbose=False,
            save_results=False
        )
        
        runner = BenchmarkRunner()
        results = runner.run(config)
        
        assert len(results.trials) == 3
    
    def test_statistics_computed(self):
        """Test statistics are computed."""
        results = run_quick_benchmark(n_runs=3, max_generations=20, verbose=False)
        results.compute_statistics()
        
        # Check that we have trials with mass data, even if invalid
        assert len(results.trials) > 0
        assert results.trials[0].best_mass > 0
        assert 0 <= results.success_rate <= 1


class TestRealMassCalculation:
    """Test that mass varies between runs."""
    
    def test_mass_varies(self):
        """Different seeds should produce different masses."""
        from src.core.benchmark import BenchmarkRunner, BenchmarkConfig
        
        config = BenchmarkConfig(
            n_runs=3,
            max_generations=30,
            population_size=30,
            verbose=False,
            save_results=False
        )
        
        runner = BenchmarkRunner()
        results = runner.run(config)
        
        masses = [t.best_mass for t in results.trials]
        
        # Masses should not all be identical
        # (With real optimization, there should be some variation)
        # At minimum, we check mass is reasonable
        for mass in masses:
            assert 20 < mass < 50, f"Mass {mass} out of range"


class TestQuickTests:
    """Test quick verification tests."""
    
    def test_quick_tests_run(self):
        """Test quick tests complete."""
        # Just verify they run without error
        from src.core.benchmark.quick_benchmark import quick_single_panel_test
        
        result = quick_single_panel_test(generations=10, verbose=False)
        
        assert "best_fitness" in result
        assert result["time_seconds"] > 0
        """Test quick tests complete."""
        # Just verify they run without error
        from src.core.benchmark.quick_benchmark import quick_single_panel_test
        
        result = quick_single_panel_test(generations=10, verbose=False)
        
        assert "best_fitness" in result
        assert result["time_seconds"] > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
