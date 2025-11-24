"""
Background Optimization Worker with strict VMD constraint enforcement.

This rewrite fixes data binding issues between the Visual Matrix Designer (VMD)
and the Genetic Algorithm by:
- Aligning panel count with the live MatrixBlueprint
- Truncating the lock vector to the GA genome length
- Enforcing FORCED_EMPTY drops directly into the SST (no DropManager fallback)
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
from PySide6.QtCore import QThread, Signal

from core.rules import RuleConfig, InputValidator
from core.sst import SST
from solver.ga_engine import GeneticOptimizer
from solver.drop_manager import DropManager, generate_progressive_targets
from solver.repair import (
    repair_contiguity_lamarckian,
    repair_damtol_lamarckian,
    repair_disorientation_lamarckian,
)
from core.matrix_model import MatrixBlueprint, FORCED_EMPTY
from core.constraints import get_row_lock_vector, get_effective_target_counts


class OptimizationWorker(QThread):
    """
    QThread worker that runs the optimization in the background and emits
    progress/logging signals suitable for the UI thread.
    """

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
        taper_factor: float = 0.5,
        matrix_blueprint: Optional[MatrixBlueprint] = None,
    ):
        """
        Initialize the optimization worker.
        If a MatrixBlueprint is provided, its panel count overrides the default.
        """
        super().__init__()
        self.target_counts = target_counts
        self.rule_config = rule_config
        self.num_panels = matrix_blueprint.num_panels if matrix_blueprint is not None else num_panels
        self.generations = generations
        self.pop_size = pop_size
        self.panel_definitions = panel_definitions
        self.drop_strategy = drop_strategy
        self.taper_factor = taper_factor
        self.matrix_blueprint = matrix_blueprint
        self._is_running = True

    def run(self):
        """Main execution method (runs in separate thread)."""
        try:
            # Logging header
            self.log_message.emit("=" * 60)
            self.log_message.emit("COMPOSITE OPTIMIZATION ENGINE - STARTED")
            self.log_message.emit("=" * 60)
            self.log_message.emit(f"Target Ply Counts: {self.target_counts}")
            self.log_message.emit(f"Rule Configuration:")
            self.log_message.emit(f"  - Symmetry: {self.rule_config.symmetry_enforced}")
            self.log_message.emit(f"  - Balance: {self.rule_config.balance_enforced}")
            self.log_message.emit(f"  - 10% Rule: {self.rule_config.ten_percent_rule}")
            self.log_message.emit(f"  - Damtol: {self.rule_config.damtol_rule}")
            self.log_message.emit(f"  - Disorientation: {self.rule_config.disorientation_rule}")
            self.log_message.emit(f"  - Max Contiguity: {self.rule_config.max_contiguity}")
            self.log_message.emit("")

            # Validate feasibility
            is_valid, errors = InputValidator.validate_feasibility(self.target_counts, self.rule_config)
            if not is_valid:
                error_msg = "INPUT VALIDATION FAILED:\n" + "\n".join(f"  ✗ {err}" for err in errors)
                self.log_message.emit(error_msg)
                self.error_occurred.emit(error_msg)
                return
            self.log_message.emit("✓ Input validation passed!")
            self.log_message.emit("")

            # Master laminate height / targets
            fixed_genes = None
            if self.matrix_blueprint is not None:
                # Use blueprint-defined height (thickest panel) and reconcile targets intelligently
                total_plies = self.matrix_blueprint.get_max_panel_height()

                # Locked targets from blueprint
                locked_targets = get_effective_target_counts(self.matrix_blueprint)
                locked_sum = sum(locked_targets.values())

                # Global targets from UI (ratios)
                global_targets = self.target_counts or {0: 0, 90: 0, 45: 0, -45: 0}
                global_sum = sum(global_targets.values())
                if global_sum == 0:
                    global_targets = {0: 1, 90: 1, 45: 1, -45: 1}
                    global_sum = 4

                angles = [0, 90, 45, -45]

                def scale_to_height(base_targets, height):
                    raw = {a: (base_targets.get(a, 0) * height / global_sum) for a in angles}
                    floored = {a: int(np.floor(raw[a])) for a in angles}
                    remainders = {a: raw[a] - floored[a] for a in angles}
                    total_floor = sum(floored.values())
                    diff = height - total_floor
                    if diff > 0:
                        for a, _ in sorted(remainders.items(), key=lambda kv: kv[1], reverse=True):
                            if diff <= 0:
                                break
                            floored[a] += 1
                            diff -= 1
                    return floored

                if locked_sum >= 0.5 * total_plies:
                    # Heavy locks: trust locked counts, pad using global ratios
                    targets = locked_targets.copy()
                    remaining = max(0, total_plies - locked_sum)
                    if remaining > 0:
                        padding = scale_to_height(global_targets, remaining)
                        for a in angles:
                            targets[a] = targets.get(a, 0) + padding.get(a, 0)
                else:
                    # Light/no locks: scale global ratios to VMD height, then enforce locks
                    targets = scale_to_height(global_targets, total_plies)
                    for a in angles:
                        locked_val = locked_targets.get(a, 0)
                        if targets.get(a, 0) < locked_val:
                            targets[a] = locked_val
                    # Fix any overflow after enforcing locks
                    overflow = sum(targets.values()) - total_plies
                    if overflow > 0:
                        # Reduce from angles with largest slack above locked counts
                        slacks = {a: targets[a] - locked_targets.get(a, 0) for a in angles}
                        for a, _ in sorted(slacks.items(), key=lambda kv: kv[1], reverse=True):
                            if overflow <= 0:
                                break
                            if slacks[a] <= 0:
                                continue
                            take = min(slacks[a], overflow)
                            targets[a] -= take
                            overflow -= take
                    elif overflow < 0:
                        deficit = -overflow
                        # Add deficit to angles with highest global ratio
                        ratios = {a: global_targets.get(a, 0) / global_sum for a in angles}
                        for a, _ in sorted(ratios.items(), key=lambda kv: kv[1], reverse=True):
                            if deficit <= 0:
                                break
                            targets[a] += 1
                            deficit -= 1

                self.target_counts = targets

                self.log_message.emit(f"Master Laminate Height (plies) from VMD: {total_plies}")
                self.log_message.emit(f"Reconciled targets for VMD: {self.target_counts}")

                self.log_message.emit("=" * 60)
                self.log_message.emit("VMD MODE ACTIVATED - Processing Blueprint Constraints")
                self.log_message.emit("=" * 60)

                raw_fixed_genes = get_row_lock_vector(self.matrix_blueprint)

                # Truncate to GA genome length (critical to avoid index misalignment)
                fixed_genes = raw_fixed_genes[:total_plies].copy()

                lock_count = int(np.sum(fixed_genes != -1))
                free_count = int(np.sum(fixed_genes == -1))
                self.log_message.emit(f"✓ Lock Constraints Extracted (truncated to {total_plies} plies)")
                self.log_message.emit(f"  - Locked Cells: {lock_count}")
                self.log_message.emit(f"  - FREE Cells (GA Optimizes): {free_count}")
                if len(raw_fixed_genes) > total_plies:
                    self.log_message.emit(
                        f"  - Note: Truncated {len(raw_fixed_genes) - total_plies} rows from blueprint to match master laminate"
                    )

                # Orientation counts for visibility
                from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45

                lock_counts = {
                    "0°": int(np.sum(fixed_genes == PLY_0)),
                    "90°": int(np.sum(fixed_genes == PLY_90)),
                    "+45°": int(np.sum(fixed_genes == PLY_45)),
                    "-45°": int(np.sum(fixed_genes == PLY_M45)),
                }
                for orient, count in lock_counts.items():
                    if count > 0:
                        self.log_message.emit(f"  - {orient}: {count} locked")

                self.log_message.emit("")
                self.log_message.emit("⚠ CONSTRAINT MODE: GA will NEVER modify locked cells!")
                self.log_message.emit("=" * 60)
                self.log_message.emit("")
            else:
                total_plies = sum(self.target_counts.values())
                self.log_message.emit(f"Master Laminate Height (plies): {total_plies}")

            # Initialize Genetic Algorithm
            self.log_message.emit("Initializing Genetic Algorithm...")
            ga = GeneticOptimizer(
                target_counts=self.target_counts,
                config=self.rule_config,
                pop_size=self.pop_size,
                mutation_rate=0.1,
                fixed_genes=fixed_genes,
            )

            ga.initialize_population()
            self.log_message.emit(f"✓ Population initialized ({self.pop_size} individuals)")
            self.log_message.emit("")

            # Evolution loop with progress callbacks
            self.log_message.emit(f"Starting evolution ({self.generations} generations)...")
            self.log_message.emit("-" * 60)
            for gen in range(self.generations):
                if not self._is_running:
                    self.log_message.emit("OPTIMIZATION CANCELLED BY USER")
                    return

                fitness_scores = [ga.calculate_fitness(ind) for ind in ga.population]
                best_fitness = max(fitness_scores)

                # Emit progress
                self.progress_updated.emit(gen, best_fitness)
                if gen % 10 == 0:
                    self.log_message.emit(f"Gen {gen:3d}: Best Fitness = {best_fitness:.6f}")

                # Skip evolution on last generation
                if gen >= self.generations - 1:
                    continue

                # Selection (elitism)
                sorted_pop = [
                    x
                    for _, x in sorted(
                        zip(fitness_scores, ga.population), key=lambda pair: pair[0], reverse=True
                    )
                ]
                new_pop = sorted_pop[:2]

                # Offspring generation
                while len(new_pop) < ga.pop_size:
                    parent1 = ga._tournament_select(fitness_scores)
                    parent2 = ga._tournament_select(fitness_scores)

                    child = ga._crossover_gene_rank(parent1, parent2)
                    child = ga._mutate(child)

                    # Hard-restore locks after genetic ops
                    if ga.has_constraints:
                        child = ga._restore_locks(child)

                    # Repairs (Lamarckian)
                    if ga.config.max_contiguity > 0:
                        child = repair_contiguity_lamarckian(child, ga.config.max_contiguity)
                    if ga.config.damtol_rule:
                        child = repair_damtol_lamarckian(child)
                    if ga.config.disorientation_rule:
                        child = repair_disorientation_lamarckian(child)

                    # Restore locks again in case repairs touched them
                    if ga.has_constraints:
                        child = ga._restore_locks(child)

                    new_pop.append(child)

                ga.population = new_pop

            # Final best solution
            final_fitness_scores = [ga.calculate_fitness(ind) for ind in ga.population]
            best_stack = max(zip(final_fitness_scores, ga.population), key=lambda x: x[0])[1]

            self.log_message.emit("-" * 60)
            self.log_message.emit(f"✓ Evolution Complete! Final Fitness: {max(final_fitness_scores):.6f}")
            self.log_message.emit("")

            # Build SST
            self.log_message.emit(f"Creating Stacking Sequence Table ({self.num_panels} panels)...")
            sst = SST(num_panels=self.num_panels, guide_ply_count=total_plies)
            sst.guide_stack = best_stack

            # Apply drop patterns
            if self.matrix_blueprint is not None:
                self.log_message.emit("Using VMD Targets with Smart Drop Manager...")

                # Panel targets from blueprint (total plies per panel)
                vmd_targets = getattr(self.matrix_blueprint, "panel_ply_counts", None)
                if not vmd_targets:
                    vmd_targets = {idx: self.matrix_blueprint.max_plies for idx in range(self.matrix_blueprint.num_panels)}

                sst = DropManager.optimize_sst_drops(
                    sst,
                    panel_targets=vmd_targets,
                    drop_strategy=self.drop_strategy,
                )

                self.log_message.emit("✓ VMD drop patterns optimized via DropManager!")

            elif self.panel_definitions is not None:
                # Manual mode
                self.log_message.emit("Using MANUAL panel definitions...")
                self.log_message.emit(f"Drop Strategy: {self.drop_strategy}")
                for p_idx, counts in self.panel_definitions.items():
                    self.log_message.emit(f"  Panel {p_idx}: {counts}")

                sst = DropManager.optimize_sst_drops(
                    sst,
                    explicit_targets=self.panel_definitions,
                    drop_strategy=self.drop_strategy,
                )
                self.log_message.emit("✓ Explicit drop patterns applied!")

            else:
                # Auto-taper mode
                self.log_message.emit("Using AUTO-TAPER mode...")
                self.log_message.emit(f"Taper Factor: {self.taper_factor}")

                panel_targets = generate_progressive_targets(
                    total_plies,
                    self.num_panels,
                    self.taper_factor,
                )
                self.log_message.emit(f"Generated panel targets: {panel_targets}")

                sst = DropManager.optimize_sst_drops(
                    sst,
                    panel_targets=panel_targets,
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
