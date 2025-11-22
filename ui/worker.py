"""
Background Worker Thread for Optimization.
Prevents GUI freezing during long-running computations.
"""
from PySide6.QtCore import QThread, Signal
from typing import Dict
import sys
from io import StringIO

from core.rules import RuleConfig, InputValidator
from core.sst import SST
from solver.ga_engine import GeneticOptimizer
from solver.drop_manager import DropManager


class OptimizationWorker(QThread):
    """
    QThread worker that runs the optimization in the background.
    Emits signals to update the GUI with progress and results.
    """

    # Signals
    progress_updated = Signal(int, float)  # (generation, best_fitness)
    optimization_finished = Signal(object)  # SST object
    log_message = Signal(str)  # Log text
    error_occurred = Signal(str)  # Error message

    def __init__(self, target_counts: Dict[int, int], rule_config: RuleConfig,
                 num_panels: int = 5, generations: int = 100, pop_size: int = 100):
        """
        Initialize the optimization worker.

        Args:
            target_counts: Dictionary {0: count, 90: count, 45: count, -45: count}
            rule_config: RuleConfig object with constraint settings
            num_panels: Number of panels in the SST (default 5)
            generations: Number of GA generations (default 100)
            pop_size: Population size for GA (default 100)
        """
        super().__init__()
        self.target_counts = target_counts
        self.rule_config = rule_config
        self.num_panels = num_panels
        self.generations = generations
        self.pop_size = pop_size
        self._is_running = True

    def run(self):
        """Main execution method (runs in separate thread)."""
        try:
            # Step 0: Validate Input
            self.log_message.emit("=" * 60)
            self.log_message.emit("COMPOSITE OPTIMIZATION ENGINE - STARTED")
            self.log_message.emit("=" * 60)
            self.log_message.emit(f"Target Ply Counts: {self.target_counts}")
            self.log_message.emit(f"Rule Configuration:")
            self.log_message.emit(f"  - Symmetry: {self.rule_config.symmetry_enforced}")
            self.log_message.emit(f"  - Balance: {self.rule_config.balance_enforced}")
            self.log_message.emit(f"  - 10% Rule: {self.rule_config.ten_percent_rule}")
            self.log_message.emit(f"  - Damtol: {self.rule_config.damtol_rule}")
            self.log_message.emit(f"  - Max Contiguity: {self.rule_config.max_contiguity}")
            self.log_message.emit("")

            # Validate feasibility
            is_valid, errors = InputValidator.validate_feasibility(
                self.target_counts, self.rule_config
            )

            if not is_valid:
                error_msg = "INPUT VALIDATION FAILED:\n" + "\n".join(f"  ✗ {err}" for err in errors)
                self.log_message.emit(error_msg)
                self.error_occurred.emit(error_msg)
                return

            self.log_message.emit("✓ Input validation passed!")
            self.log_message.emit("")

            # Step 1: Initialize Genetic Optimizer
            self.log_message.emit("Initializing Genetic Algorithm...")
            ga = GeneticOptimizer(
                target_counts=self.target_counts,
                config=self.rule_config,
                pop_size=self.pop_size,
                mutation_rate=0.1
            )

            # Initialize population
            ga.initialize_population()
            self.log_message.emit(f"✓ Population initialized ({self.pop_size} individuals)")
            self.log_message.emit("")

            # Step 2: Run Evolution with Progress Tracking
            self.log_message.emit(f"Starting evolution ({self.generations} generations)...")
            self.log_message.emit("-" * 60)

            # Custom evolution loop with progress signals
            for gen in range(self.generations):
                if not self._is_running:
                    self.log_message.emit("OPTIMIZATION CANCELLED BY USER")
                    return

                # Evaluate current generation
                fitness_scores = [ga.calculate_fitness(ind) for ind in ga.population]
                best_fitness = max(fitness_scores)

                # Emit progress
                self.progress_updated.emit(gen, best_fitness)

                # Log every 10 generations
                if gen % 10 == 0:
                    log_msg = f"Gen {gen:3d}: Best Fitness = {best_fitness:.6f}"
                    self.log_message.emit(log_msg)

                # Perform evolution step (selection, crossover, mutation)
                if gen < self.generations - 1:  # Don't evolve after last generation
                    sorted_pop = [x for _, x in sorted(
                        zip(fitness_scores, ga.population),
                        key=lambda pair: pair[0],
                        reverse=True
                    )]

                    # Keep best 2 (elitism)
                    new_pop = sorted_pop[:2]

                    # Generate offspring
                    while len(new_pop) < ga.pop_size:
                        parent1 = ga._tournament_select(fitness_scores)
                        parent2 = ga._tournament_select(fitness_scores)
                        child = ga._crossover_gene_rank(parent1, parent2)
                        child = ga._mutate(child)

                        # Apply repairs
                        from solver.repair import repair_contiguity_lamarckian, repair_damtol_lamarckian
                        if ga.config.max_contiguity > 0:
                            child = repair_contiguity_lamarckian(child, ga.config.max_contiguity)
                        if ga.config.damtol_rule:
                            child = repair_damtol_lamarckian(child)

                        new_pop.append(child)

                    ga.population = new_pop

            # Get final best solution
            final_fitness_scores = [ga.calculate_fitness(ind) for ind in ga.population]
            best_stack = max(zip(final_fitness_scores, ga.population),
                           key=lambda x: x[0])[1]

            self.log_message.emit("-" * 60)
            self.log_message.emit(f"✓ Evolution Complete! Final Fitness: {max(final_fitness_scores):.6f}")
            self.log_message.emit("")

            # Step 3: Create SST Structure
            total_plies = sum(self.target_counts.values())
            self.log_message.emit(f"Creating Stacking Sequence Table ({self.num_panels} panels)...")

            sst = SST(num_panels=self.num_panels, guide_ply_count=total_plies)
            sst.guide_stack = best_stack

            # Step 4: Generate Drop Patterns
            self.log_message.emit("Generating optimized drop patterns...")

            # Create progressive drop pattern (each panel has fewer plies)
            panel_targets = {}
            for i in range(self.num_panels):
                # Linear taper: First panel has all plies, last has 50%
                factor = 1.0 - (i / self.num_panels) * 0.5
                panel_targets[i] = int(total_plies * factor)

            self.log_message.emit(f"Panel targets: {panel_targets}")

            sst = DropManager.optimize_sst_drops(sst, panel_targets)

            self.log_message.emit("✓ Drop patterns optimized!")
            self.log_message.emit("")
            self.log_message.emit("=" * 60)
            self.log_message.emit("OPTIMIZATION COMPLETE - SST READY!")
            self.log_message.emit("=" * 60)

            # Emit final result
            self.optimization_finished.emit(sst)

        except Exception as e:
            error_msg = f"CRITICAL ERROR: {str(e)}"
            self.log_message.emit(error_msg)
            self.error_occurred.emit(error_msg)
            import traceback
            self.log_message.emit(traceback.format_exc())

    def stop(self):
        """Request thread to stop gracefully."""
        self._is_running = False
