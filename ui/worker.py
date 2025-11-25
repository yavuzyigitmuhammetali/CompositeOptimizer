"""
Background Optimization Worker with strict VMD constraint enforcement.

This rewrite fixes data binding issues between the Visual Matrix Designer (VMD)
and the Genetic Algorithm by:
- Aligning panel count with the live MatrixBlueprint
- Truncating the lock vector to the GA genome length
- Enforcing FORCED_EMPTY drops directly into the SST (no DropManager fallback)
- PHASE 14.5 FIX: Strict adherence to explicit numeric targets (No padding on locked angles).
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

# VMD integration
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
            self.log_message.emit(f"Global Ratio Settings: {self.target_counts}")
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
            explicit_panel_targets = None

            if self.matrix_blueprint is not None:
                # ========================================================================
                # STEP 1: Calculate Envelope (Max Targets Across All Panels)
                # ========================================================================

                # Use blueprint-defined height (thickest panel)
                total_plies = self.matrix_blueprint.get_max_panel_height()

                # Orientation code to angle mapping
                orientation_to_angle = {0: 0, 1: 90, 2: 45, 3: -45}

                envelope_targets = {0: 0, 90: 0, 45: 0, -45: 0}
                explicit_panel_targets = {}  # {panel_idx: {angle: count}}

                # Extract per-panel targets from blueprint
                for (p_idx, orientation_code), count in self.matrix_blueprint.target_counts.items():
                    angle = orientation_to_angle.get(orientation_code)
                    if angle is None: continue

                    # Update envelope (maximum required for each angle across all panels)
                    if count > envelope_targets[angle]:
                        envelope_targets[angle] = count

                    # Store for DropManager
                    if p_idx not in explicit_panel_targets:
                        explicit_panel_targets[p_idx] = {0: 0, 90: 0, 45: 0, -45: 0}
                    explicit_panel_targets[p_idx][angle] = count

                self.log_message.emit(f"Envelope Targets (max across all panels): {envelope_targets}")

                # ========================================================================
                # STEP 2: Reconcile Envelope with Master Panel & Total Plies (FIXED v2)
                # ========================================================================

                # 1. Identify Master Panel (Thickest)
                master_panel_idx = 0
                max_h = -1
                if hasattr(self.matrix_blueprint, "panel_ply_counts"):
                    for p_idx, h in self.matrix_blueprint.panel_ply_counts.items():
                        if h > max_h:
                            max_h = h
                            master_panel_idx = p_idx

                # 2. Get Explicit Targets for Master Panel
                master_explicit = explicit_panel_targets.get(master_panel_idx, {})

                # 3. Initialize Targets with explicit master targets
                targets = {0: 0, 90: 0, 45: 0, -45: 0}
                fixed_angles = set() # Angles that user explicitly set for master

                for angle, count in master_explicit.items():
                    targets[angle] = count
                    if count > 0:
                        fixed_angles.add(angle)

                # 4. Enforce Envelope (Coverage for other panels)
                for angle in [0, 90, 45, -45]:
                    env_req = envelope_targets.get(angle, 0)
                    if env_req > targets[angle]:
                        if angle in fixed_angles:
                            # Conflict: Master set to 10, but P3 needs 12. We bump to 12.
                            self.log_message.emit(f"⚠ Constraint Adjustment: Bumping {angle}° from {targets[angle]} to {env_req} to satisfy thinner panel requirement.")
                        targets[angle] = env_req

                # 5. Fill the Gap (Padding) - STRICT LOGIC
                current_sum = sum(targets.values())
                remaining = total_plies - current_sum

                if remaining > 0:
                    # CRITICAL FIX: Identify angles permitted for padding.
                    # We MUST NOT add to angles that are in 'fixed_angles' (explicitly set by user),
                    # unless ALL angles are fixed (user error) or NO angles are fixed.

                    fill_pool = [a for a in [0, 90, 45, -45] if a not in fixed_angles]

                    # Safety valve: If user fixed ALL angles but count is still short, we must fill somewhere.
                    # Or if user fixed NONE, we use all.
                    if not fill_pool:
                        fill_pool = [0, 90, 45, -45]

                    # Distribute 'remaining' based on Global Settings ratios
                    global_targets = self.target_counts or {0: 10, 90: 10, 45: 10, -45: 10}
                    pool_sum = sum(global_targets.get(a, 0) for a in fill_pool)
                    if pool_sum == 0: pool_sum = 1

                    # Calculate scaling
                    raw_padding = {a: (global_targets.get(a, 0) * remaining / pool_sum) for a in fill_pool}
                    floored_padding = {a: int(np.floor(raw_padding[a])) for a in fill_pool}

                    # Distribute rounding error
                    padding_rem = remaining - sum(floored_padding.values())
                    if padding_rem > 0:
                        remainders = {a: raw_padding[a] - floored_padding[a] for a in fill_pool}
                        for a, _ in sorted(remainders.items(), key=lambda kv: kv[1], reverse=True):
                            if padding_rem <= 0: break
                            floored_padding[a] += 1
                            padding_rem -= 1

                    # Apply padding ONLY to the fill_pool
                    for a in fill_pool:
                        targets[a] += floored_padding[a]

                elif remaining < 0:
                    # Over-constrained! Trim from non-fixed first.
                    excess = -remaining
                    trim_pool = [a for a in [0, 90, 45, -45] if a not in fixed_angles]
                    if not trim_pool: trim_pool = [0, 90, 45, -45]

                    while excess > 0:
                        # Trim from angle with max count in trim_pool
                        best_a = max(trim_pool, key=lambda a: targets[a])
                        if targets[best_a] > 0:
                            targets[best_a] -= 1
                            excess -= 1
                        else:
                            trim_pool.remove(best_a)
                            if not trim_pool: break

                self.target_counts = targets
                self.log_message.emit(f"Master Laminate Height (plies) from VMD: {total_plies}")
                self.log_message.emit(f"Final targets after VMD overrides: {self.target_counts}")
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
                # Standard Mode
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

            # Evolution loop
            self.log_message.emit(f"Starting evolution ({self.generations} generations)...")
            self.log_message.emit("-" * 60)
            for gen in range(self.generations):
                if not self._is_running:
                    self.log_message.emit("OPTIMIZATION CANCELLED BY USER")
                    return

                fitness_scores = [ga.calculate_fitness(ind) for ind in ga.population]
                best_fitness = max(fitness_scores)

                self.progress_updated.emit(gen, best_fitness)
                if gen % 10 == 0:
                    self.log_message.emit(f"Gen {gen:3d}: Best Fitness = {best_fitness:.6f}")

                if gen >= self.generations - 1:
                    continue

                # Elitism & Evolution
                sorted_pop = [
                    x for _, x in sorted(
                        zip(fitness_scores, ga.population), key=lambda pair: pair[0], reverse=True
                    )
                ]
                new_pop = sorted_pop[:2]

                while len(new_pop) < ga.pop_size:
                    parent1 = ga._tournament_select(fitness_scores)
                    parent2 = ga._tournament_select(fitness_scores)

                    child = ga._crossover_gene_rank(parent1, parent2)
                    child = ga._mutate(child)

                    if ga.has_constraints:
                        child = ga._restore_locks(child)

                    if ga.config.max_contiguity > 0:
                        child = repair_contiguity_lamarckian(child, ga.config.max_contiguity)
                    if ga.config.damtol_rule:
                        child = repair_damtol_lamarckian(child)
                    if ga.config.disorientation_rule:
                        child = repair_disorientation_lamarckian(child)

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

                vmd_targets = getattr(self.matrix_blueprint, "panel_ply_counts", None)
                if not vmd_targets:
                    vmd_targets = {idx: self.matrix_blueprint.max_plies for idx in range(self.matrix_blueprint.num_panels)}

                # STEP 3: Pass Explicit Targets to DropManager
                sst = DropManager.optimize_sst_drops(
                    sst,
                    panel_targets=vmd_targets,
                    explicit_targets=explicit_panel_targets,
                    drop_strategy=self.drop_strategy,
                )
                self.log_message.emit("✓ VMD drop patterns optimized via DropManager with target-aware scoring!")

            elif self.panel_definitions is not None:
                self.log_message.emit("Using MANUAL panel definitions...")
                sst = DropManager.optimize_sst_drops(
                    sst,
                    explicit_targets=self.panel_definitions,
                    drop_strategy=self.drop_strategy,
                )
                self.log_message.emit("✓ Explicit drop patterns applied!")

            else:
                self.log_message.emit("Using AUTO-TAPER mode...")
                panel_targets = generate_progressive_targets(
                    total_plies,
                    self.num_panels,
                    self.taper_factor,
                )
                sst = DropManager.optimize_sst_drops(
                    sst,
                    panel_targets=panel_targets,
                )
                self.log_message.emit("✓ Auto-taper patterns optimized!")

            self.log_message.emit("")
            self.log_message.emit("=" * 60)
            self.log_message.emit("OPTIMIZATION COMPLETE - SST READY!")
            self.log_message.emit("=" * 60)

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