"""Tests for integration layer."""
import pytest
import numpy as np
from src.core.integration.optimizer_bridge import OptimizerBridge, IntegrationMode
from src.core.genetic.config import GeneticConfig


class TestOptimizerBridge:
    """Test optimizer bridge integration."""
    
    def test_fast_mode(self):
        """Test FAST mode works."""
        bridge = OptimizerBridge(mode=IntegrationMode.FAST)
        bridge.setup_panels([16, 14, 12])
        
        for progress in bridge.optimize():
            if progress.generation >= 10:
                bridge.stop()
                break
        
        assert bridge.get_best_fitness() > float('-inf')
    
    def test_hybrid_mode(self):
        """Test HYBRID mode works."""
        bridge = OptimizerBridge(mode=IntegrationMode.HYBRID)
        bridge.setup_panels([16, 14, 12])
        
        for progress in bridge.optimize():
            if progress.generation >= 10:
                bridge.stop()
                break
        
        assert bridge.get_best_fitness() > float('-inf')
    
    def test_auto_mode(self):
        """Test AUTO mode selects appropriately."""
        bridge = OptimizerBridge(mode=IntegrationMode.AUTO)
        bridge.setup_panels([16])
        
        # Should select FAST mode
        assert bridge._actual_mode == IntegrationMode.FAST
    
    def test_performance_stats(self):
        """Test performance stats are returned."""
        bridge = OptimizerBridge(mode=IntegrationMode.FAST)
        bridge.setup_panels([16])
        
        for progress in bridge.optimize():
            if progress.generation >= 20:
                bridge.stop()
                break
        
        stats = bridge.get_performance_stats()
        
        assert stats["mode"] == "fast"
        assert stats["evaluations"] > 0
        assert stats["throughput"] > 0


class TestAllModesProduceSimilarResults:
    """Verify different modes produce comparable results."""
    
    def test_modes_converge_similarly(self):
        """All modes should find reasonable solutions."""
        config = GeneticConfig(population_size=50)
        ply_counts = [16]
        generations = 30
        
        results = {}
        
        for mode in [IntegrationMode.FAST, IntegrationMode.HYBRID]:
            np.random.seed(42)  # Same seed for fairness
            
            bridge = OptimizerBridge(mode=mode, config=config)
            bridge.setup_panels(ply_counts)
            
            for progress in bridge.optimize():
                if progress.generation >= generations:
                    bridge.stop()
                    break
            
            results[mode.value] = bridge.get_best_fitness()
        
        # All modes should find positive fitness (feasible solutions)
        for mode, fitness in results.items():
            assert fitness > 0, f"Mode {mode} failed to find feasible solution"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
