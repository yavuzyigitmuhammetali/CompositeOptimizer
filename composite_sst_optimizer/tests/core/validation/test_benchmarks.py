"""Tests for industry benchmarks."""
import pytest
from src.core.validation.benchmarks.horseshoe_18panel import HorseshoeBenchmark, HorseshoeValidator
from src.core.validation.benchmarks.le_riche_haftka import LeRicheHaftkaBenchmark, AnalyticalCLT
from src.core.validation.benchmarks.materials import IM7_8552, AS4_3501_6

class TestHorseshoeBenchmark:
    def test_benchmark_setup(self):
        benchmark = HorseshoeBenchmark()
        assert benchmark.get_panel_count() == 18
        assert benchmark.material.name == "IM7/8552"
        assert benchmark.best_known_mass == 28.63
        
    def test_adjacency(self):
        benchmark = HorseshoeBenchmark()
        # Check some known adjacencies
        assert 2 in benchmark.adjacency[1]
        assert 7 in benchmark.adjacency[1]
        assert 5 in benchmark.adjacency[12]
        assert 6 in benchmark.adjacency[12]
        
    def test_validation_logic(self):
        validator = HorseshoeValidator()
        
        # Test optimal mass
        valid, msg = validator.validate_against_known_solution(28.63)
        assert valid
        assert "within tolerance" in msg
        
        # Test bad mass
        valid, msg = validator.validate_against_known_solution(35.0)
        assert not valid
        assert "exceeds tolerance" in msg
        
        # Test impossibly low mass
        valid, msg = validator.validate_against_known_solution(20.0)
        assert not valid
        assert "impossibly low" in msg

class TestLeRicheHaftkaBenchmark:
    def test_benchmark_setup(self):
        benchmark = LeRicheHaftkaBenchmark(material=AS4_3501_6)
        assert benchmark.ply_count == 36
        assert benchmark.material.name == "AS4/3501-6"
        
    def test_optimal_sequence_validity(self):
        benchmark = LeRicheHaftkaBenchmark(material=AS4_3501_6)
        optimal = benchmark.get_full_optimal_sequence()
        
        assert len(optimal) == 36
        # Check symmetry
        assert optimal[:18] == optimal[18:][::-1]
        
    def test_buckling_factor_calculation(self):
        # Test that optimal sequence has high buckling factor
        benchmark = LeRicheHaftkaBenchmark(material=AS4_3501_6)
        optimal = benchmark.get_full_optimal_sequence()
        
        # Compute D matrix
        A, B, D = AnalyticalCLT.compute_ABD_matrices(optimal, AS4_3501_6)
        
        factor = benchmark.calculate_buckling_factor(optimal, D)
        # Should be >= 1.0 for optimal solution (assuming load is critical load)
        # The benchmark load is the critical load for the optimal design, so factor should be approx 1.0
        assert factor >= 0.99
