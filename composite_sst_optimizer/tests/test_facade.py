"""Tests for Facade API."""
import pytest
from src.api.facade import CompositeOptimizer, QuickOptimizer, OptimizationMode


class TestCompositeOptimizer:
    def test_create_optimizer(self):
        optimizer = CompositeOptimizer()
        assert optimizer.mode == OptimizationMode.AUTOMATIC
    
    def test_setup_panels(self):
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([20, 18, 16, 14, 12])
        
        assert optimizer._panel_set is not None
        assert optimizer._panel_set.panel_count == 5
        assert optimizer._panel_set.max_plies == 20
    
    def test_setup_panels_reorders(self):
        optimizer = CompositeOptimizer()
        # Wrong order - should be reordered
        optimizer.setup_panels([12, 20, 16])
        
        assert optimizer._panel_set[0].ply_count == 20
        assert optimizer._panel_set[1].ply_count == 16
        assert optimizer._panel_set[2].ply_count == 12
    
    def test_setup_manual_mode(self):
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16])
        optimizer.setup_manual_mode({0: 4, 90: 4, 45: 4, -45: 4})
        
        assert optimizer.mode == OptimizationMode.MANUAL
    
    def test_lock_position(self):
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16])
        optimizer.lock_position(0, 0, 45)
        
        assert optimizer.mode == OptimizationMode.ADVANCED
        assert len(optimizer._user_constraints.matrix_locks) == 1
    
    def test_optimize_runs(self):
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16, 14, 12])
        
        generations_run = 0
        for progress in optimizer.optimize():
            generations_run += 1
            if generations_run >= 5:
                optimizer.stop()
                break
        
        assert generations_run >= 5
        assert optimizer.get_best_fitness() > float('-inf')
    
    def test_get_best_sst(self):
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16, 14])
        
        for progress in optimizer.optimize():
            if progress.generation >= 3:
                optimizer.stop()
                break
        
        sst = optimizer.get_best_sst()
        # May or may not have SST depending on run
        # Just verify no crash
    
    def test_validate(self):
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16, 14])
        
        for progress in optimizer.optimize():
            if progress.generation >= 5:
                optimizer.stop()
                break
        
        result = optimizer.validate()
        assert "valid" in result


class TestQuickOptimizer:
    def test_generate_quasi_isotropic(self):
        laminate = QuickOptimizer.generate_quasi_isotropic(16)
        
        assert laminate.ply_count == 16
        assert laminate.is_symmetric()
    
    def test_optimize_single_laminate(self):
        laminate = QuickOptimizer.optimize_single_laminate(16, generations=10)
        
        assert laminate.ply_count == 16


class TestOptimizationSettings:
    def test_default_settings(self):
        optimizer = CompositeOptimizer()
        
        assert optimizer.settings.population_size == 100
        assert optimizer.settings.mutation_rate == 0.15
    
    def test_custom_settings(self):
        optimizer = CompositeOptimizer()
        optimizer.settings.population_size = 200
        optimizer.settings.mutation_rate = 0.25
        
        assert optimizer.settings.population_size == 200
        assert optimizer.settings.mutation_rate == 0.25


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
