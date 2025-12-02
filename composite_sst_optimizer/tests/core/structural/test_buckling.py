"""Tests for buckling analysis."""
import pytest
import numpy as np
import sys
from pathlib import Path

# Add project root so `src` package is discoverable
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from src.core.structural.buckling import BucklingAnalyzer, BucklingResult


class TestBucklingAnalyzer:
    """Test buckling analyzer."""
    
    def test_initialization(self):
        analyzer = BucklingAnalyzer()
        assert analyzer.Q is not None
        assert analyzer.Q.shape == (3, 3)
    
    def test_d_matrix_computation(self):
        analyzer = BucklingAnalyzer()
        
        # Simple cross-ply
        sequence = [0, 90, 90, 0]
        D = analyzer.compute_D_matrix(sequence)
        
        assert D.shape == (3, 3)
        assert D[0, 0] > 0
        assert D[1, 1] > 0
    
    def test_thicker_is_stiffer(self):
        analyzer = BucklingAnalyzer()
        
        thin = [0, 90, 90, 0]  # 4 plies
        thick = [0, 90, 0, 90, 90, 0, 90, 0]  # 8 plies
        
        D_thin = analyzer.compute_D_matrix(thin)
        D_thick = analyzer.compute_D_matrix(thick)
        
        assert D_thick[0, 0] > D_thin[0, 0]
    
    def test_buckling_factor(self):
        analyzer = BucklingAnalyzer()
        
        sequence = [45, 0, -45, 90, 90, -45, 0, 45]
        
        result = analyzer.compute_buckling_factor(
            sequence,
            Nx=-100000,  # 100 kN/m compression
            Ny=-50000,
            a=0.5,
            b=0.5
        )
        
        assert isinstance(result, BucklingResult)
        assert result.load_factor > 0
        assert len(result.mode) == 2
    
    def test_more_plies_higher_factor(self):
        analyzer = BucklingAnalyzer()
        
        seq_16 = [45, 0, -45, 90] * 4
        seq_32 = [45, 0, -45, 90] * 8
        
        result_16 = analyzer.compute_buckling_factor(seq_16, -200000, -100000, 0.5, 0.5)
        result_32 = analyzer.compute_buckling_factor(seq_32, -200000, -100000, 0.5, 0.5)
        
        assert result_32.load_factor > result_16.load_factor
    
    def test_find_minimum_plies(self):
        analyzer = BucklingAnalyzer()
        
        min_plies = analyzer.find_minimum_plies(
            Nx=-100000,
            Ny=-50000,
            a=0.5,
            b=0.5,
            max_plies=48,
            min_plies=8,
            safety_factor=1.1
        )
        
        assert min_plies >= 8
        assert min_plies <= 48
        assert min_plies % 2 == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
