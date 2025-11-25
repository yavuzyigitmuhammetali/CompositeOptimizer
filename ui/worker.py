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

    Phase 9.7 Update: Generates predictive panel masks for Auto-Taper and Manual modes
    to enable "Weakest Link Fitness" across all optimization modes.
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
        self.vmd_predictive_masks = {}  # Store predictive masks for VMD mode

    @staticmethod
    def _generate_predictive_masks(total_plies: int, panel_counts: Dict[int, int]) -> list:
        """
        Generate predictive panel masks for Auto-Taper and Manual modes.

        This function simulates a "Balanced Drop" strategy (standard industry practice)
        where plies are removed in a geometrically distributed manner to preserve symmetry.

        The GA will use these masks to validate derived panels BEFORE DropManager runs,
        enabling "Weakest Link Fitness" for all optimization modes, not just VMD.

        Args:
            total_plies: Total number of plies in master laminate
            panel_counts: Dictionary mapping panel_idx -> target ply count
                         e.g., {0: 40, 1: 35, 2: 30, 3: 25, 4: 20}

        Returns:
            List[np.ndarray]: List of boolean masks (one per panel)
                             mask[i] = True if ply i survives in that panel

        Algorithm:
            For each panel, we keep plies at indices that are evenly distributed
            across the master laminate using np.linspace. This approximates the
            behavior of DropManager's balanced drop strategy.

        Example:
            >>> total_plies = 10
            >>> panel_counts = {0: 10, 1: 6, 2: 4}
            >>> masks = _generate_predictive_masks(total_plies, panel_counts)
            >>> # Panel 0: All 10 plies (master)
            >>> # Panel 1: Keep plies at indices [0, 2, 4, 5, 7, 9] (evenly distributed)
            >>> # Panel 2: Keep plies at indices [0, 3, 6, 9] (evenly distributed)

        Time Complexity: O(n * m) where n = num_panels, m = total_plies
        """
        masks = []

        # Sort panels by index to ensure consistent ordering
        sorted_panels = sorted(panel_counts.items(), key=lambda x: x[0])

        for panel_idx, target_count in sorted_panels:
            # Initialize mask with all False (all plies dropped)
            mask = np.zeros(total_plies, dtype=bool)

            # Handle edge cases
            if target_count <= 0:
                # Empty panel (all dropped)
                masks.append(mask)
                continue
            elif target_count >= total_plies:
                # Full panel (master laminate, no drops)
                mask[:] = True
                masks.append(mask)
                continue

            # Core Algorithm: Geometrically distribute kept plies
            # Use np.linspace to get evenly spaced indices across [0, total_plies-1]
            kept_indices = np.linspace(0, total_plies - 1, target_count)
            kept_indices = np.round(kept_indices).astype(int)

            # Remove duplicates and ensure validity
            kept_indices = np.unique(kept_indices)
            kept_indices = kept_indices[kept_indices < total_plies]

            # Set mask to True for kept indices
            mask[kept_indices] = True

            masks.append(mask)

        return masks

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

            # ========================================================================
            # PHASE 9.7 FIX: Generate Panel Masks for Weakest Link Fitness
            # ========================================================================
            panel_masks = None

            if self.matrix_blueprint is not None:
                # ========================================================================
                # PHASE 17 FIX: Predictive Masks for VMD (Target-Aware)
                # ========================================================================
                self.log_message.emit("=" * 60)
                self.log_message.emit("GENERATING PREDICTIVE MASKS FOR VMD (TARGET-AWARE)")
                self.log_message.emit("=" * 60)

                panel_masks = []
                self.vmd_predictive_masks = {}  # Store masks to apply directly to SST later

                # Helper to generate balanced drops (Simulation of DropManager)
                def get_balanced_mask(total, target):
                    if target >= total:
                        return np.ones(total, dtype=bool)
                    # Simulate balanced drop strategy
                    indices = np.round(np.linspace(0, total - 1, target)).astype(int)
                    m = np.zeros(total, dtype=bool)
                    m[indices] = True
                    return m

                for panel_idx in range(self.matrix_blueprint.num_panels):
                    # 1. Get explicit FORCED_EMPTY mask from painting
                    panel_column = self.matrix_blueprint.grid[:total_plies, panel_idx]
                    # FORCED_EMPTY is -2. Mask is True for KEEP (not empty).
                    paint_mask = (panel_column != -2)

                    # 2. Get numeric target from spinbox input
                    # Default to total_plies if not set
                    target_h = self.matrix_blueprint.panel_ply_counts.get(panel_idx, total_plies)

                    # 3. Combine Logic:
                    painted_count = np.sum(paint_mask)

                    if painted_count <= target_h:
                        # User painted enough drops manually -> Trust Paint
                        final_mask = paint_mask
                        source = "Paint (Manual)"
                    else:
                        # User set numeric target (e.g. 20) but didn't paint drops (or painted fewer)
                        # We must predict what DropManager will do to reach the target
                        predictive_mask = get_balanced_mask(total_plies, target_h)

                        # Intersect: Must respect painted drops AND predicted drops
                        final_mask = paint_mask & predictive_mask
                        source = f"Predictive (Target: {target_h})"

                    panel_masks.append(final_mask)
                    self.vmd_predictive_masks[panel_idx] = final_mask  # CRITICAL: Store for later!

                    ply_count = np.sum(final_mask)
                    dropped_count = total_plies - ply_count
                    self.log_message.emit(
                        f"  Panel {panel_idx + 1}: {ply_count} plies ({dropped_count} dropped). Source: {source}"
                    )

                self.log_message.emit(
                    f"✓ Generated {len(panel_masks)} masks. GA will validate post-drop rules!"
                )
                self.log_message.emit("⚠ CRITICAL: These masks will be ENFORCED on final SST (no DropManager recalculation)")
                self.log_message.emit("=" * 60)
                self.log_message.emit("")

            else:
                # AUTO-TAPER or MANUAL MODE: Generate predictive masks
                self.log_message.emit("=" * 60)
                self.log_message.emit("GENERATING PREDICTIVE PANEL MASKS FOR WEAKEST LINK FITNESS")
                self.log_message.emit("=" * 60)

                # Determine panel targets based on mode
                panel_targets = None

                if self.panel_definitions is not None:
                    # MANUAL MODE: Use user-provided panel definitions
                    self.log_message.emit("Mode: MANUAL (Using explicit panel definitions)")

                    # Convert panel_definitions to panel_targets format
                    # panel_definitions: {panel_idx: {angle: count}}
                    # panel_targets: {panel_idx: total_ply_count}
                    panel_targets = {}
                    for panel_idx, angle_counts in self.panel_definitions.items():
                        total_count = sum(angle_counts.values())
                        panel_targets[panel_idx] = total_count

                    self.log_message.emit(f"  Explicit targets: {panel_targets}")

                else:
                    # AUTO-TAPER MODE: Generate progressive targets
                    self.log_message.emit(
                        f"Mode: AUTO-TAPER (taper_factor={self.taper_factor})"
                    )

                    panel_targets = generate_progressive_targets(
                        total_plies,
                        self.num_panels,
                        self.taper_factor,
                    )

                    self.log_message.emit(f"  Progressive targets: {panel_targets}")

                # Generate predictive masks using balanced drop heuristic
                if panel_targets:
                    panel_masks = self._generate_predictive_masks(total_plies, panel_targets)

                    # Log mask info
                    for panel_idx, mask in enumerate(panel_masks):
                        ply_count = np.sum(mask)
                        dropped_count = total_plies - ply_count
                        self.log_message.emit(
                            f"  Panel {panel_idx + 1}: {ply_count} plies "
                            f"({dropped_count} predicted drops)"
                        )

                    self.log_message.emit(
                        f"✓ Generated {len(panel_masks)} predictive masks using balanced drop strategy"
                    )
                    self.log_message.emit(
                        "⚠ GA will now validate EVERY predicted panel for contiguity/disorientation!"
                    )
                    self.log_message.emit(
                        "⚠ Note: Predictions based on geometric distribution (standard industry practice)"
                    )
                    self.log_message.emit("=" * 60)
                    self.log_message.emit("")

            # Initialize Genetic Algorithm
            self.log_message.emit("Initializing Genetic Algorithm...")
            ga = GeneticOptimizer(
                target_counts=self.target_counts,
                config=self.rule_config,
                pop_size=self.pop_size,
                mutation_rate=0.1,
                fixed_genes=fixed_genes,
                panel_masks=panel_masks,  # Phase 9.7: Pass panel masks!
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
                # ========================================================================
                # PHASE 17.2 FIX: Direct Mask Application (Bypass DropManager)
                # ========================================================================
                self.log_message.emit("=" * 60)
                self.log_message.emit("APPLYING PREDICTIVE MASKS DIRECTLY TO SST (ENFORCING GA ASSUMPTIONS)")
                self.log_message.emit("=" * 60)

                # CRITICAL: Apply the EXACT masks the GA validated against
                # This ensures Model-Reality alignment (no recalculation by DropManager)
                for panel_idx, mask in self.vmd_predictive_masks.items():
                    sst.panel_masks[panel_idx] = mask
                    ply_count = np.sum(mask)
                    self.log_message.emit(
                        f"  Panel {panel_idx + 1}: Enforced {ply_count} plies (LOCKED to GA prediction)"
                    )

                self.log_message.emit(
                    f"✓ Applied {len(self.vmd_predictive_masks)} masks directly to SST"
                )
                self.log_message.emit(
                    "⚠ DropManager bypassed - Using deterministic geometry-based masks only"
                )
                self.log_message.emit("=" * 60)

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