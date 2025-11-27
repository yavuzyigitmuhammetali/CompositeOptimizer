"""
Anytime Optimization Worker - Master Ply Integration
====================================================

Bridges the GUI (MatrixBlueprint) with the new HybridAnytimeGeneticOptimizer.

Responsibilities:
- Convert 2D MatrixBlueprint into MasterSequence + panel ply counts
- Run the hybrid optimizer in a background thread
- Convert DualChromosome results back into a Blueprint (FORCED_EMPTY for drops)
- Stream live updates to the UI without mutating the original blueprint
"""

from typing import Dict, Optional
import time
import numpy as np
from PySide6.QtCore import QThread, Signal

from core.matrix_model import (
    MatrixBlueprint,
    FORCED_EMPTY,
    MasterSequence,
    ANGLE_TO_CODE,
)
from core.rules import RuleConfig
from solver.ga_engine import HybridAnytimeGeneticOptimizer, DualChromosome
from solver.topology import generate_topology
from solver.drop_manager import generate_progressive_targets
from solver.fitness_vectorized import build_target_tensor


class AnytimeOptimizationWorker(QThread):
    """
    QThread worker for the hybrid anytime optimizer.

    Signals:
        progress_updated: (generation, fitness, stagnation)
        solution_found: (MatrixBlueprint) - emitted on improvement
        log_message: (str)
        error_occurred: (str)
        optimization_complete: (MatrixBlueprint)
    """

    progress_updated = Signal(int, float, int)
    solution_found = Signal(object)
    log_message = Signal(str)
    error_occurred = Signal(str)
    optimization_complete = Signal(object)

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
        cataclysm_intensity: float = 0.5,
    ):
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

        self.optimizer: Optional[HybridAnytimeGeneticOptimizer] = None
        self._stop_requested = False
        self._generation = 0
        self._stagnation = 0
        self._last_best = (-float("inf"), -float("inf"))  # Tuple for lexicographic comparison
        self._base_blueprint = matrix_blueprint.copy() if matrix_blueprint else None
        self._panel_counts = self._derive_panel_counts()

    # ------------------------------------------------------------------
    # Core thread execution
    # ------------------------------------------------------------------
    def _build_panel_target_tensor(self) -> Optional[np.ndarray]:
        """
        Build per-panel target tensor from blueprint's target_counts.

        CRITICAL: Handles -1 (IGNORE) sentinels from UI properly.

        Returns:
            np.ndarray: shape (num_panels, 4), dtype=int64
                       -1 = IGNORE (no constraint)
                       >= 0 = target count
            or None if no targets defined
        """
        if self.matrix_blueprint is None:
            # Fallback: use global target_counts with proportional scaling
            if not self.target_counts:
                return None
            return build_target_tensor(
                self.target_counts,
                self._panel_counts,
                strategy="proportional"
            )

        # Extract per-panel targets from blueprint
        num_panels = len(self._panel_counts)
        angles = [0, 90, 45, -45]

        # Initialize with -1 (IGNORE)
        tensor = np.full((num_panels, 4), -1, dtype=np.int64)

        # Populate from blueprint.target_counts
        # Format: {(panel_idx, orientation): count}
        for (panel_idx, orientation), count in self.matrix_blueprint.target_counts.items():
            if panel_idx < num_panels and orientation in [0, 1, 2, 3]:
                angle_idx = orientation  # orientation codes match index positions
                # count can be -1 (IGNORE) or > 0 (explicit target)
                tensor[panel_idx, angle_idx] = count

        # Check if any targets were set (not all -1)
        if (tensor >= 0).any():
            return tensor
        else:
            return None  # No targets defined

    def run(self):
        try:
            self._log_start()

            # Build master sequence and target tensor
            master_seq = self._build_master_sequence()
            target_tensor = self._build_panel_target_tensor()

            # Log target tensor info
            if target_tensor is not None:
                num_active = (target_tensor >= 0).sum()
                self.log_message.emit(f"Per-panel targets enabled: {num_active} active constraints")
                self.log_message.emit(f"Target tensor shape: {target_tensor.shape}")
            else:
                self.log_message.emit("No per-panel targets defined (all free)")

            # CRITICAL FIX: Pass panel_target_counts to enable per-panel constraints
            self.optimizer = HybridAnytimeGeneticOptimizer(
                master_sequence=master_seq,
                panel_ply_counts=self._panel_counts,
                config=self.rule_config,
                panel_target_counts=target_tensor,  # NEW: Pass target tensor
                pop_size=self.pop_size,
                mutation_rate=0.1,
                priority_mutation_rate=0.05,
                freeze_priority_generations=25,
            )

            chunk = 5  # generations per iteration before emitting updates
            while not self._stop_requested:
                self.optimizer.evolve(generations=chunk)
                self._generation += chunk

                # CRITICAL FIX: Handle tuple fitness
                best_fit_tuple = self.optimizer.best_fitness  # (-hard, -soft)

                # Check for improvement using lexicographic tuple comparison
                if best_fit_tuple > self._last_best:
                    self._stagnation = 0
                    self._last_best = best_fit_tuple
                    best = self.optimizer.best
                    if best is not None:
                        bp = self._genome_to_blueprint(best)
                        self.solution_found.emit(bp)

                    # Log improvement with detailed breakdown
                    hard_penalty = -best_fit_tuple[0]
                    soft_penalty = -best_fit_tuple[1]

                    # Extract granular penalty breakdown from fitness details
                    breakdown = self._format_penalty_breakdown(best)

                    self.log_message.emit(
                        f"Gen {self._generation}: IMPROVEMENT! "
                        f"Hard={hard_penalty:.2f}, Soft={soft_penalty:.2f} {breakdown}"
                    )
                else:
                    self._stagnation += chunk

                # Convert tuple fitness to display value for UI (0-100%)
                hard_penalty = -best_fit_tuple[0]
                display_fitness = 1.0 / (1.0 + hard_penalty) if hard_penalty >= 0 else 1.0
                display_fitness = max(0.0, min(1.0, display_fitness))  # Clamp to [0, 1]

                self.progress_updated.emit(self._generation, display_fitness, self._stagnation)

                # Light sleep to keep UI responsive
                time.sleep(0.001)

            # Final emission
            if self.optimizer and self.optimizer.best is not None:
                final_bp = self._genome_to_blueprint(self.optimizer.best)
                self.optimization_complete.emit(final_bp)

            self.log_message.emit("Optimization loop exited.")

        except Exception as e:
            msg = f"CRITICAL ERROR: {e}"
            self.log_message.emit(msg)
            self.error_occurred.emit(msg)

    def stop(self):
        """Request the worker loop to stop."""
        self._stop_requested = True

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _log_start(self):
        self.log_message.emit("=" * 60)
        self.log_message.emit("ANYTIME OPTIMIZATION ENGINE (Master Ply)")
        self.log_message.emit("LEXICOGRAPHIC FITNESS (Hard/Soft Separation)")
        self.log_message.emit("=" * 60)
        self.log_message.emit(f"Population Size: {self.pop_size}")
        self.log_message.emit(f"Stagnation Threshold: {self.stagnation_threshold}")
        self.log_message.emit(f"Cataclysm Intensity: {self.cataclysm_intensity}")
        self.log_message.emit(f"Panels: {len(self._panel_counts)}")
        self.log_message.emit(f"Master Plies: {self._panel_counts and max(self._panel_counts.values())}")
        self.log_message.emit("")

    def _derive_panel_counts(self) -> Dict[int, int]:
        if self.matrix_blueprint is not None:
            return dict(self.matrix_blueprint.panel_ply_counts)

        # Fallback: generate tapered counts if no blueprint is provided
        total_plies = sum(self.target_counts.values())
        targets = generate_progressive_targets(total_plies, self.num_panels, self.taper_factor)
        return targets

    def _build_master_sequence(self) -> MasterSequence:
        if self.matrix_blueprint is not None:
            return MasterSequence.from_blueprint(self.matrix_blueprint)

        total_plies = sum(self.target_counts.values())
        return MasterSequence.empty(total_plies, default_angle=0)

    def _genome_to_blueprint(self, genome: DualChromosome) -> MatrixBlueprint:
        mask = generate_topology(genome.master_angles, genome.priority_values, self._panel_counts)

        if self._base_blueprint is not None:
            bp = self._base_blueprint.copy()
        else:
            bp = MatrixBlueprint(mask.shape[1], mask.shape[0])

        for p in range(bp.num_panels):
            panel_mask = mask[p] if p < mask.shape[0] else np.zeros(bp.max_plies, dtype=bool)
            for r in range(bp.max_plies):
                in_bounds = r < panel_mask.shape[0]
                keep = in_bounds and bool(panel_mask[r])
                if keep:
                    angle = int(genome.master_angles[r]) if r < genome.master_angles.shape[0] else 0
                    bp.grid[r, p] = np.int8(ANGLE_TO_CODE.get(angle, 0))
                else:
                    bp.grid[r, p] = FORCED_EMPTY

        return bp

    def _format_penalty_breakdown(self, genome: DualChromosome) -> str:
        """
        Format granular penalty breakdown from genome fitness details.

        Maps internal penalty names to short codes for compact logging.

        Returns:
            str: Formatted string like "[Hard: Bal=2.0, Sym=0.5] [Soft: Grp=12.5, Stg=24.0]"
        """
        if not hasattr(genome, '_fitness_details') or not genome._fitness_details:
            return ""

        details = genome._fitness_details

        # Map internal names to short codes
        hard_mapping = {
            'balance_penalty': 'Bal',
            'symmetry_penalty': 'Sym',
            'ten_percent_penalty': '10%',
            'disorientation_violations': 'Dis',
            'contiguity_overage': 'Con',
            'target_count_penalty': 'Tgt',
            'damtol_penalty': 'Dam',
            'covering_penalty': 'Cov',
            'delta_n_penalty': 'ΔN',
        }

        soft_mapping = {
            'grouping_penalty': 'Grp',
            'staggering_penalty': 'Stg',
        }

        def extract_penalties(mapping, details):
            """Extract non-zero penalties from details dict."""
            penalties = []
            for key, code in mapping.items():
                if key in details:
                    val = details[key]
                    # Handle both scalar and array values
                    if isinstance(val, (np.ndarray, list)):
                        # For arrays, use max value as representative
                        penalty_val = float(np.max(val)) if len(val) > 0 else 0.0
                    else:
                        penalty_val = float(val)

                    # Only include non-zero penalties
                    if penalty_val > 0.01:  # Small threshold to avoid floating point noise
                        penalties.append(f"{code}={penalty_val:.1f}")
            return penalties

        hard_penalties = extract_penalties(hard_mapping, details)
        soft_penalties = extract_penalties(soft_mapping, details)

        # Build formatted string
        parts = []
        if hard_penalties:
            parts.append(f"[Hard: {', '.join(hard_penalties)}]")
        if soft_penalties:
            parts.append(f"[Soft: {', '.join(soft_penalties)}]")

        return ' '.join(parts) if parts else ""
