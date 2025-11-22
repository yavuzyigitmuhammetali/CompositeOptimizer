"""
Background Worker Thread for Optimization.
Prevents GUI freezing during long-running computations.

Phase 9.5 Update: Hybrid Control Support
- Auto Mode: Progressive taper with automatic drop calculation
- Manual Mode: Explicit panel definitions with custom drop strategy
"""
from PySide6.QtCore import QThread, Signal
from typing import Dict, Optional
import sys
from io import StringIO

from core.rules import RuleConfig, InputValidator
from core.sst import SST
from solver.ga_engine import GeneticOptimizer
from solver.drop_manager import DropManager, generate_progressive_targets


class OptimizationWorker(QThread):
    """
    QThread worker that runs the optimization in the background.
    Emits signals to update the GUI with progress and results.

    Phase 9.5: Supports Auto and Manual panel configuration modes.
    """

    # Signals
    progress_updated = Signal(int, float)  # (generation, best_fitness)
    optimization_finished = Signal(object)  # SST object
    log_message = Signal(str)  # Log text
    error_occurred = Signal(str)  # Error message

    def __init__(
        self,
        target_counts: Dict[int, int],
        rule_config: RuleConfig,
        num_panels: int = 5,
        generations: int = 100,
        pop_size: int = 100,
        panel_definitions: Optional[Dict[int, Dict[int, int]]] = None,
        drop_strategy: str = "balanced",
        taper_factor: float = 0.5
    ):
        """
        Initialize the optimization worker.

        Args:
            target_counts: Master laminate ply counts {0: n, 90: n, 45: n, -45: n}
            rule_config: RuleConfig object with constraint settings
            num_panels: Number of panels in the SST
            generations: Number of GA generations
            pop_size: Population size for GA

            Phase 9.5 Parameters:
            panel_definitions: Optional explicit panel configs {panel_idx: {0: n, 90: n, ...}}
                             If None, uses Auto Mode with progressive taper
            drop_strategy: "balanced" | "drop_90_first" | "drop_0_first" | "outer_first"
            taper_factor: For auto mode, how much to taper (0.0 - 1.0)
        """
        super().__init__()
        self.target_counts = target_counts
        self.rule_config = rule_config
        self.num_panels = num_panels
        self.generations = generations
        self.pop_size = pop_size
        self.panel_definitions = panel_definitions  # NEW: Manual mode
        self.drop_strategy = drop_strategy  # NEW: Drop strategy
        self.taper_factor = taper_factor  # NEW: Auto taper factor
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

            # Step 4: Generate Drop Patterns (Phase 9.5: Hybrid Mode)
            if self.panel_definitions is not None:
                # MANUAL MODE: Use explicit panel definitions
                self.log_message.emit("Using MANUAL panel definitions...")
                self.log_message.emit(f"Drop Strategy: {self.drop_strategy}")
                for p_idx, counts in self.panel_definitions.items():
                    self.log_message.emit(f"  Panel {p_idx}: {counts}")

                sst = DropManager.optimize_sst_drops(
                    sst,
                    explicit_targets=self.panel_definitions,
                    drop_strategy=self.drop_strategy
                )

                self.log_message.emit("✓ Explicit drop patterns applied!")

            else:
                # AUTO MODE: Use progressive taper
                self.log_message.emit("Using AUTO-TAPER mode...")
                self.log_message.emit(f"Taper Factor: {self.taper_factor}")

                # Generate progressive targets
                panel_targets = generate_progressive_targets(
                    total_plies,
                    self.num_panels,
                    self.taper_factor
                )

                self.log_message.emit(f"Generated panel targets: {panel_targets}")

                sst = DropManager.optimize_sst_drops(
                    sst,
                    panel_targets=panel_targets
                )

                self.log_message.emit("✓ Auto-taper patterns optimized!")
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
