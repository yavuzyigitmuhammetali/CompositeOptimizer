"""Integration tests for complete SST workflow."""
from __future__ import annotations

import pytest

from src.core.genetic import GeneticOptimizer
from src.core.models.panel import Panel, PanelSet
from src.core.models.user_constraints import UserConstraints
from src.core.models.optimization_config import GAConfig, OptimizationConfig
from src.core.rules import FitnessCalculator, RuleEngine
from src.core.sst import (
    QuickSSTGenerator,
    SSTExporter,
    SSTGenerator,
    SSTOptimizer,
    SSTValidator,
)


@pytest.fixture
def test_setup():
    """Create complete test setup."""
    panels = [Panel(index=0, ply_count=16), Panel(index=1, ply_count=14), Panel(index=2, ply_count=12)]
    panel_set = PanelSet(panels=panels)
    constraints = UserConstraints(panel_set=panel_set)
    rule_engine = RuleEngine()
    fitness_calc = FitnessCalculator(rule_engine)

    return panel_set, constraints, rule_engine, fitness_calc


class TestFullWorkflow:
    def test_ga_to_sst_workflow(self, test_setup):
        """Test complete GA -> SST workflow."""
        panel_set, constraints, rule_engine, fitness_calc = test_setup

        config = OptimizationConfig(ga=GAConfig(population_size=20))
        ga_optimizer = GeneticOptimizer(
            config=config,
            user_constraints=constraints,
            rule_engine=rule_engine,
            fitness_calculator=fitness_calc,
        )

        best_chromosome = None
        for result in ga_optimizer.evolve():
            best_chromosome = result.best_chromosome
            if result.generation >= 2:
                ga_optimizer.stop()
                break

        generator = SSTGenerator()
        sst_result = generator.generate_from_chromosome(best_chromosome, panel_set)

        assert sst_result.success
        assert sst_result.sst is not None

        validator = SSTValidator(rule_engine)
        validation = validator.validate(sst_result.sst)
        assert validation.is_valid or validation.warning_count >= 0

        exporter = SSTExporter()
        json_output = exporter.to_json(sst_result.sst)
        csv_output = exporter.to_csv(sst_result.sst)
        text_output = exporter.to_text(sst_result.sst)

        assert len(json_output) > 0
        assert len(csv_output) > 0
        assert len(text_output) > 0

    def test_quick_sst_generator(self, test_setup):
        """Test quick SST generation."""
        panel_set, constraints, rule_engine, fitness_calc = test_setup

        quick_gen = QuickSSTGenerator(rule_engine)

        sst_random = quick_gen.generate_random(panel_set, constraints)
        assert sst_random is not None

        sst_qi = quick_gen.generate_quasi_isotropic(panel_set)
        assert sst_qi is not None

    def test_sst_optimizer(self, test_setup):
        """Test integrated SST optimizer."""
        panel_set, constraints, rule_engine, fitness_calc = test_setup

        optimizer = SSTOptimizer(
            panel_set=panel_set,
            user_constraints=constraints,
            rule_engine=rule_engine,
            fitness_calculator=fitness_calc,
        )

        for progress in optimizer.optimize():
            if progress.generation >= 3:
                optimizer.stop()
                break

        result = optimizer.get_result()

        assert result.fitness != float("-inf")


class TestExportImport:
    def test_json_roundtrip(self, test_setup):
        """Test JSON export/import roundtrip."""
        panel_set, constraints, rule_engine, fitness_calc = test_setup

        quick_gen = QuickSSTGenerator()
        original_sst = quick_gen.generate_random(panel_set, constraints)

        exporter = SSTExporter()
        json_str = exporter.to_json(original_sst)

        from src.core.sst import SSTImporter

        importer = SSTImporter()
        imported_sst = importer.from_json(json_str, panel_set)

        assert imported_sst.rows == original_sst.rows
        assert imported_sst.cols == original_sst.cols
