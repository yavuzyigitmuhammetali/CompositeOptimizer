"""Tests for stress and scalability."""
import pytest
from src.core.validation.stress.scalability import ScalabilityTester, ScalabilityResult
from src.api.facade import CompositeOptimizer

class TestScalability:
    def test_small_scale_run(self):
        """Run a small scale test to ensure mechanism works."""
        def optimizer_factory(config):
            opt = CompositeOptimizer()
            # Setup panels based on config
            n_panels = config.get("panel_count", 1)
            max_plies = config.get("ply_count", 16)
            # Create decreasing ply counts
            counts = [max(4, max_plies - 2*i) for i in range(n_panels)]
            opt.setup_panels(counts)
            opt.settings.population_size = config.get("pop_size", 20)
            return opt
            
        configs = [
            {"ply_count": 16, "panel_count": 2, "pop_size": 10}
        ]
        
        results = ScalabilityTester.test_scaling(optimizer_factory, configs, generations=5)
        
        assert len(results) == 1
        result = results[0]
        assert result.correctness_passed
        assert result.execution_time > 0
