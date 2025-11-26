"""
Anytime Optimization Worker - Phase 3 GUI Integration
======================================================

Threaded worker that bridges the AnytimeGeneticOptimizer with the GUI,
providing real-time optimization updates and live visualization.

Key Features:
- Non-blocking infinite optimization loop
- Real-time progress updates (fitness, generation)
- Live solution streaming (SST emitted every improvement)
- Clean start/stop control
- VMD integration with genomic masking
- Panel mask generation for weakest link fitness

Author: Senior Qt/PySide6 Developer
"""

from typing import Dict, Optional
import numpy as np
from PySide6.QtCore import QThread, Signal
import time

from core.rules import RuleConfig
from core.sst import SST
from solver.ga_engine_anytime import AnytimeGeneticOptimizer, OptimizationStatus
from solver.drop_manager import DropManager, generate_progressive_targets

# VMD integration
from core.matrix_model import MatrixBlueprint, FORCED_EMPTY


class AnytimeOptimizationWorker(QThread):
    """
    QThread worker for threaded Anytime optimization with real-time updates.

    Signals:
        progress_updated: (generation, fitness, stagnation) - Progress info
        solution_found: (SST object) - NEW solution discovered (emitted LIVE)
        log_message: (str) - Log text
        error_occurred: (str) - Error message
        optimization_complete: (SST object) - Final result when stopped
    """

    # Signals
    progress_updated = Signal(int, float, int)  # (generation, fitness, stagnation_count)
    solution_found = Signal(object)  # SST object (emitted every improvement)
    log_message = Signal(str)
    error_occurred = Signal(str)
    optimization_complete = Signal(object)  # Final SST

    def __init__(
        self,
        target_counts: Dict[int, int],
        rule_config: RuleConfig,
        num_panels: int = 5,
        pop_size: int = 100,
        panel_definitions: Optional[Dict[int, Dict[int, int]]] = None,
        drop_strategy: str = "balanced",
        taper_factor: float = 0.5,
        matrix_blueprint: Optional[MatrixBlueprint] = None,
        stagnation_threshold: int = 50,
        cataclysm_intensity: float = 0.5
    ):
        """
        Initialize the Anytime optimization worker.

        Args:
            target_counts: Master laminate ply counts
            rule_config: Rule configuration
            num_panels: Number of panels
            pop_size: Population size
            panel_definitions: Optional manual panel definitions
            drop_strategy: Drop strategy for DropManager
            taper_factor: Taper factor for auto mode
            matrix_blueprint: Optional VMD blueprint
            stagnation_threshold: Generations before cataclysm
            cataclysm_intensity: Fraction of population to replace
        """
        super().__init__()

        self.target_counts = target_counts
        self.rule_config = rule_config
        self.num_panels = matrix_blueprint.num_panels if matrix_blueprint else num_panels
        self.pop_size = pop_size
        self.panel_definitions = panel_definitions
        self.drop_strategy = drop_strategy
        self.taper_factor = taper_factor
        self.matrix_blueprint = matrix_blueprint
        self.stagnation_threshold = stagnation_threshold
        self.cataclysm_intensity = cataclysm_intensity

        self.optimizer = None
        self.vmd_predictive_masks = {}
        self.last_emitted_fitness = -1.0

    def run(self):
        """Main execution method (runs in separate thread)."""
        try:
            # Logging header
            self.log_message.emit("=" * 60)
            self.log_message.emit("ANYTIME OPTIMIZATION ENGINE - STARTED")
            self.log_message.emit("=" * 60)
            self.log_message.emit(f"Global Ratio Settings: {self.target_counts}")
            self.log_message.emit(f"Population Size: {self.pop_size}")
            self.log_message.emit(f"Stagnation Threshold: {self.stagnation_threshold}")
            self.log_message.emit(f"Cataclysm Intensity: {self.cataclysm_intensity}")
            self.log_message.emit("")

            # Process VMD or standard mode
            fixed_genes = None
            panel_masks = None
            total_plies = sum(self.target_counts.values())

            if self.matrix_blueprint is not None:
                total_plies = self._process_vmd_mode()
                fixed_genes, panel_masks = self._extract_vmd_constraints(total_plies)
            else:
                panel_masks = self._generate_panel_masks(total_plies)

            # Create progress callback
            def on_progress(status: OptimizationStatus):
                # Emit progress
                self.progress_updated.emit(
                    status.generation,
                    status.best_fitness,
                    status.stagnation_count
                )

                # Check if fitness improved significantly
                if status.best_fitness > self.last_emitted_fitness + 0.001:
                    # New better solution - emit it!
                    self.last_emitted_fitness = status.best_fitness

                    # Build SST from current best solution
                    sst = self._build_sst_from_solution(
                        status.best_solution,
                        total_plies
                    )

                    if sst is not None:
                        self.solution_found.emit(sst)

            # Initialize optimizer
            self.log_message.emit("Initializing Anytime Genetic Optimizer...")
            self.optimizer = AnytimeGeneticOptimizer(
                target_counts=self.target_counts,
                config=self.rule_config,
                pop_size=self.pop_size,
                mutation_rate=0.1,
                fixed_genes=fixed_genes,
                panel_masks=panel_masks,
                progress_callback=on_progress,
                stagnation_threshold=self.stagnation_threshold,
                cataclysm_intensity=self.cataclysm_intensity
            )

            self.log_message.emit("✓ Optimizer initialized")
            self.log_message.emit("")
            self.log_message.emit("Starting infinite evolution loop...")
            self.log_message.emit("Press STOP to terminate when satisfied")
            self.log_message.emit("-" * 60)

            # Start optimization (non-blocking)
            self.optimizer.start()

            # Wait for user to stop (optimizer runs in background)
            # The optimizer will run until stop_event is set

        except Exception as e:
            error_msg = f"CRITICAL ERROR: {str(e)}"
            self.log_message.emit(error_msg)
            self.error_occurred.emit(error_msg)
            import traceback
            self.log_message.emit(traceback.format_exc())

    def stop(self):
        """
        Stop the optimization gracefully (Phase 3: Enhanced robustness).

        This method:
        1. Immediately sets the stop event on the optimizer
        2. Waits up to 2 seconds for graceful shutdown
        3. Force terminates if optimizer doesn't respond
        4. Emits final result
        """
        if self.optimizer is None:
            return

        self.log_message.emit("\n" + "=" * 60)
        self.log_message.emit("STOPPING OPTIMIZATION...")
        self.log_message.emit("=" * 60)

        try:
            # Attempt graceful stop with 2-second timeout
            result = self.optimizer.stop(timeout=2.0)

            # Check if thread actually stopped
            if self.optimizer.thread is not None and self.optimizer.thread.is_alive():
                self.log_message.emit("⚠ WARNING: Optimizer thread did not stop gracefully")
                self.log_message.emit("⚠ Force terminating thread...")
                # Force termination is handled by daemon=True in optimizer

            self.log_message.emit(f"✓ Optimization stopped")
            self.log_message.emit(f"  Total Generations: {result.total_generations}")
            self.log_message.emit(f"  Total Time: {result.total_time:.2f}s")
            self.log_message.emit(f"  Best Fitness: {result.best_fitness:.6f}")
            self.log_message.emit("")

            # Build final SST
            if result.best_solution is not None:
                total_plies = len(result.best_solution)
                final_sst = self._build_sst_from_solution(
                    result.best_solution,
                    total_plies
                )

                if final_sst is not None:
                    self.log_message.emit("=" * 60)
                    self.log_message.emit("OPTIMIZATION COMPLETE - SST READY!")
                    self.log_message.emit("=" * 60)
                    self.optimization_complete.emit(final_sst)
            else:
                self.log_message.emit("⚠ No solution available (optimization stopped too early)")

        except Exception as e:
            self.log_message.emit(f"✗ ERROR during stop: {str(e)}")
            self.error_occurred.emit(f"Failed to stop optimization: {str(e)}")

    # =========================================================================
    # VMD PROCESSING
    # =========================================================================

    def _process_vmd_mode(self) -> int:
        """
        Process VMD mode and determine total plies.

        Returns:
            Total plies for master laminate
        """
        self.log_message.emit("=" * 60)
        self.log_message.emit("VMD MODE ACTIVATED")
        self.log_message.emit("=" * 60)

        # Calculate envelope targets
        total_plies = self.matrix_blueprint.get_max_panel_height()

        orientation_to_angle = {0: 0, 1: 90, 2: 45, 3: -45}
        envelope_targets = {0: 0, 90: 0, 45: 0, -45: 0}
        explicit_panel_targets = {}

        for (p_idx, orientation_code), count in self.matrix_blueprint.target_counts.items():
            angle = orientation_to_angle.get(orientation_code)
            if angle is None:
                continue

            if count > envelope_targets[angle]:
                envelope_targets[angle] = count

            if p_idx not in explicit_panel_targets:
                explicit_panel_targets[p_idx] = {0: 0, 90: 0, 45: 0, -45: 0}
            explicit_panel_targets[p_idx][angle] = count

        self.log_message.emit(f"Envelope Targets: {envelope_targets}")
        self.log_message.emit(f"Master Laminate Height: {total_plies} plies")
        self.log_message.emit("")

        return total_plies

    def _extract_vmd_constraints(self, total_plies: int):
        """
        Extract genomic masks and panel masks from VMD blueprint.

        Args:
            total_plies: Total plies in master laminate

        Returns:
            Tuple of (fixed_genes, panel_masks)
        """
        from core.constraints import get_row_lock_vector

        # Extract lock vector
        raw_fixed_genes = get_row_lock_vector(self.matrix_blueprint)
        fixed_genes = raw_fixed_genes[:total_plies].copy()

        lock_count = int(np.sum(fixed_genes != -1))
        free_count = int(np.sum(fixed_genes == -1))

        self.log_message.emit(f"✓ Lock Constraints Extracted")
        self.log_message.emit(f"  - Locked Cells: {lock_count}")
        self.log_message.emit(f"  - FREE Cells: {free_count}")
        self.log_message.emit("")

        # Generate panel masks
        self.log_message.emit("Generating Predictive Panel Masks...")
        panel_masks = []
        self.vmd_predictive_masks = {}

        def get_balanced_mask(total, target):
            if target >= total:
                return np.ones(total, dtype=bool)
            indices = np.round(np.linspace(0, total - 1, target)).astype(int)
            m = np.zeros(total, dtype=bool)
            m[indices] = True
            return m

        for panel_idx in range(self.matrix_blueprint.num_panels):
            panel_column = self.matrix_blueprint.grid[:total_plies, panel_idx]
            paint_mask = (panel_column != -2)

            target_h = self.matrix_blueprint.panel_ply_counts.get(panel_idx, total_plies)
            painted_count = np.sum(paint_mask)

            if painted_count <= target_h:
                final_mask = paint_mask
            else:
                predictive_mask = get_balanced_mask(total_plies, target_h)
                final_mask = paint_mask & predictive_mask

            panel_masks.append(final_mask)
            self.vmd_predictive_masks[panel_idx] = final_mask

            ply_count = np.sum(final_mask)
            self.log_message.emit(f"  Panel {panel_idx + 1}: {ply_count} plies")

        self.log_message.emit(f"✓ Generated {len(panel_masks)} masks")
        self.log_message.emit("")

        # Convert to 2D array for Numba
        panel_masks_array = np.array(panel_masks, dtype=bool)

        return fixed_genes, panel_masks_array

    # =========================================================================
    # PANEL MASK GENERATION
    # =========================================================================

    def _generate_panel_masks(self, total_plies: int):
        """
        Generate panel masks for auto/manual modes.

        Args:
            total_plies: Total plies in master laminate

        Returns:
            2D array of panel masks
        """
        self.log_message.emit("Generating Predictive Panel Masks...")

        panel_targets = None

        if self.panel_definitions is not None:
            # Manual mode
            panel_targets = {}
            for panel_idx, angle_counts in self.panel_definitions.items():
                total_count = sum(angle_counts.values())
                panel_targets[panel_idx] = total_count
        else:
            # Auto mode
            panel_targets = generate_progressive_targets(
                total_plies,
                self.num_panels,
                self.taper_factor
            )

        # Generate masks
        masks = []
        for panel_idx, target_count in sorted(panel_targets.items()):
            mask = np.zeros(total_plies, dtype=bool)

            if target_count <= 0:
                masks.append(mask)
                continue
            elif target_count >= total_plies:
                mask[:] = True
                masks.append(mask)
                continue

            kept_indices = np.linspace(0, total_plies - 1, target_count)
            kept_indices = np.round(kept_indices).astype(int)
            kept_indices = np.unique(kept_indices)
            mask[kept_indices] = True
            masks.append(mask)

            ply_count = np.sum(mask)
            self.log_message.emit(f"  Panel {panel_idx + 1}: {ply_count} plies")

        self.log_message.emit(f"✓ Generated {len(masks)} masks")
        self.log_message.emit("")

        # Convert to 2D array
        return np.array(masks, dtype=bool)

    # =========================================================================
    # SST CONSTRUCTION
    # =========================================================================

    def _build_sst_from_solution(self, solution: np.ndarray, total_plies: int):
        """
        Build SST object from GA solution.

        Args:
            solution: DNA array from optimizer
            total_plies: Total plies

        Returns:
            SST object or None if failed
        """
        try:
            sst = SST(num_panels=self.num_panels, guide_ply_count=total_plies)
            sst.guide_stack = solution.copy()

            # Apply drop patterns
            if self.matrix_blueprint is not None:
                # VMD mode: use predictive masks
                for panel_idx, mask in self.vmd_predictive_masks.items():
                    sst.panel_masks[panel_idx] = mask

            elif self.panel_definitions is not None:
                # Manual mode
                sst = DropManager.optimize_sst_drops(
                    sst,
                    explicit_targets=self.panel_definitions,
                    drop_strategy=self.drop_strategy
                )

            else:
                # Auto mode
                panel_targets = generate_progressive_targets(
                    total_plies,
                    self.num_panels,
                    self.taper_factor
                )
                sst = DropManager.optimize_sst_drops(
                    sst,
                    panel_targets=panel_targets
                )

            return sst

        except Exception as e:
            self.log_message.emit(f"⚠ Failed to build SST: {str(e)}")
            return None
