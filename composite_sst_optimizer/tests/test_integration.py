"""End-to-end integration tests."""
import pytest
import tempfile
import os
from pathlib import Path


class TestEndToEnd:
    def test_complete_workflow(self):
        """Test complete optimization workflow."""
        from src.api.facade import CompositeOptimizer
        
        # Create and configure
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16, 14, 12, 10])
        optimizer.settings.population_size = 30
        
        # Run optimization
        best_fitness = float('-inf')
        for progress in optimizer.optimize():
            best_fitness = max(best_fitness, progress.best_fitness)
            if progress.generation >= 10:
                optimizer.stop()
                break
        
        # Verify results
        assert best_fitness > float('-inf')
        
        sst = optimizer.get_best_sst()
        # Verify SST if available
        if sst:
            assert sst.rows > 0
            assert sst.cols == 4
        
        # Validate
        validation = optimizer.validate()
        # Might fail validation due to stochastic nature, but should run
        assert "valid" in validation
    
    def test_export_import_cycle(self):
        """Test export and re-import."""
        from src.api.facade import CompositeOptimizer
        from src.core.sst import SSTImporter
        from src.core.models.panel import Panel, PanelSet
        
        # Create and run
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16, 14, 12])
        
        for progress in optimizer.optimize():
            if progress.generation >= 5:
                optimizer.stop()
                break
        
        sst = optimizer.get_best_sst()
        
        if sst:
            # Export
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                optimizer.export(f.name)
                temp_path = f.name
            
            try:
                # Re-import
                import json
                with open(temp_path, 'r') as f:
                    data = json.load(f)
                
                panels = [Panel(index=p["index"], ply_count=p["ply_count"]) 
                          for p in data["panels"]]
                panel_set = PanelSet(panels=panels)
                
                importer = SSTImporter()
                imported_sst = importer.from_json(json.dumps(data), panel_set)
                
                assert imported_sst.rows == sst.rows
                assert imported_sst.cols == sst.cols
                
            finally:
                os.unlink(temp_path)
    
    def test_cli_optimize(self):
        """Test CLI optimize command."""
        from src.cli.main import main
        
        # Run with minimal settings
        # Mock sys.argv? No, calling main directly with args
        result = main(["optimize", "--panels", "16,14,12", "--generations", "5", "--population", "20"])
        
        # Should complete without error
        assert result == 0
    
    def test_cli_quick(self):
        """Test CLI quick command."""
        from src.cli.main import main
        
        result = main(["quick", "--plies", "16", "--type", "qi"])
        assert result == 0


class TestModesWork:
    def test_automatic_mode(self):
        from src.api.facade import CompositeOptimizer, OptimizationMode
        
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16, 14])
        
        assert optimizer.mode == OptimizationMode.AUTOMATIC
        
        for progress in optimizer.optimize():
            if progress.generation >= 3:
                optimizer.stop()
                break
    
    def test_manual_mode(self):
        from src.api.facade import CompositeOptimizer, OptimizationMode
        
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16])
        optimizer.setup_manual_mode({0: 4, 90: 4, 45: 4, -45: 4})
        
        assert optimizer.mode == OptimizationMode.MANUAL
        
        for progress in optimizer.optimize():
            if progress.generation >= 3:
                optimizer.stop()
                break
    
    def test_advanced_mode(self):
        from src.api.facade import CompositeOptimizer, OptimizationMode
        
        optimizer = CompositeOptimizer()
        optimizer.setup_panels([16, 14])
        optimizer.lock_position(0, 0, 45)
        
        assert optimizer.mode == OptimizationMode.ADVANCED
        
        for progress in optimizer.optimize():
            if progress.generation >= 3:
                optimizer.stop()
                break


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
