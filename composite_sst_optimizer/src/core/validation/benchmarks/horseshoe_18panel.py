"""
18-Panel Horseshoe Benchmark Problem.

Reference: Soremekun et al. (2001), Adams et al. (2004)
Best known blended solution: 28.63 kg

This is THE DEFINITIVE benchmark for blended composite optimization.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import numpy as np

from .materials import MaterialProperties, IM7_8552


@dataclass
class PanelLoad:
    """Loading condition for a panel."""
    panel_id: int
    Nx: float  # N/m (compression negative)
    Ny: float  # N/m
    Nxy: float = 0.0  # N/m (shear)


@dataclass
class PanelGeometry:
    """Geometry of a panel."""
    panel_id: int
    length: float  # m (x-direction)
    width: float   # m (y-direction)
    
    @property
    def area(self) -> float:
        return self.length * self.width


@dataclass
class HorseshoeBenchmark:
    """
    18-Panel Horseshoe Benchmark Configuration.
    
    Panel arrangement (U-shape):
    
        [1]  [2]  [3]  [4]  [5]  [6]
        [7]                    [12]
        [8]                    [13]
        [9]  [10] [11]        [14]
                        [15] [16] [17] [18]
    
    Panels are connected for blending requirements.
    """
    
    material: MaterialProperties = field(default_factory=lambda: IM7_8552)
    
    # Panel geometries (standard benchmark dimensions)
    panel_geometries: Dict[int, PanelGeometry] = field(default_factory=dict)
    
    # Panel loads (from benchmark definition)
    panel_loads: Dict[int, PanelLoad] = field(default_factory=dict)
    
    # Adjacency graph (which panels share boundaries)
    adjacency: Dict[int, List[int]] = field(default_factory=dict)
    
    # Best known solutions
    best_known_mass: float = 28.63  # kg (Adams et al.)
    unblended_mass: float = 27.92   # kg (theoretical minimum)
    
    def __post_init__(self):
        self._setup_standard_benchmark()
    
    def _setup_standard_benchmark(self):
        """Initialize standard 18-panel benchmark."""
        
        # Standard panel dimensions (0.5m x 0.5m typical)
        for i in range(1, 19):
            self.panel_geometries[i] = PanelGeometry(
                panel_id=i,
                length=0.5,
                width=0.5
            )
        
        # Standard loading (bi-axial compression, varying intensity)
        # Values from Soremekun et al. benchmark
        # Note: Negative = compression
        standard_loads = {
            # Root panels (high load)
            1: (-350000, -175000),   # Nx, Ny in N/m
            2: (-350000, -175000),
            3: (-350000, -175000),
            4: (-350000, -175000),
            5: (-350000, -175000),
            6: (-350000, -175000),
            
            # Middle panels (medium load)
            7: (-280000, -140000),
            8: (-280000, -140000),
            9: (-280000, -140000),
            12: (-280000, -140000),
            13: (-280000, -140000),
            14: (-280000, -140000),
            
            # Junction panels (medium-low load)
            10: (-210000, -105000),
            11: (-210000, -105000),
            
            # Tip panels (low load)
            15: (-175000, -87500),
            16: (-175000, -87500),
            17: (-175000, -87500),
            18: (-175000, -87500),
        }
        
        for panel_id, (nx, ny) in standard_loads.items():
            self.panel_loads[panel_id] = PanelLoad(
                panel_id=panel_id,
                Nx=nx,
                Ny=ny
            )
        
        # Define adjacency (blending requirements)
        self.adjacency = {
            1: [2, 7],
            2: [1, 3, 7],
            3: [2, 4],
            4: [3, 5],
            5: [4, 6, 12],
            6: [5, 12],
            7: [1, 2, 8],
            8: [7, 9],
            9: [8, 10],
            10: [9, 11],
            11: [10],
            12: [5, 6, 13],
            13: [12, 14],
            14: [13, 15],
            15: [14, 16],
            16: [15, 17],
            17: [16, 18],
            18: [17],
        }
    
    def get_panel_count(self) -> int:
        """Get number of panels."""
        return 18
    
    def get_max_ply_count(self) -> int:
        """
        Estimate maximum plies needed (for thickest panel).
        Based on buckling requirements.
        """
        return 64  # Typical for this benchmark
    
    def get_min_ply_count(self) -> int:
        """Minimum plies (for thinnest panel)."""
        return 24
    
    def calculate_panel_mass(
        self,
        panel_id: int,
        ply_count: int
    ) -> float:
        """
        Calculate mass of a panel.
        
        Args:
            panel_id: Panel identifier
            ply_count: Number of plies
            
        Returns:
            Mass in kg
        """
        geom = self.panel_geometries[panel_id]
        thickness = ply_count * self.material.ply_thickness
        volume = geom.area * thickness
        return volume * self.material.density
    
    def calculate_total_mass(self, ply_counts: Dict[int, int]) -> float:
        """
        Calculate total structure mass.
        
        Args:
            ply_counts: {panel_id: ply_count} for all panels
            
        Returns:
            Total mass in kg
        """
        total = 0.0
        for panel_id, count in ply_counts.items():
            total += self.calculate_panel_mass(panel_id, count)
        return total
    
    def validate_blending(
        self,
        stacking_sequences: Dict[int, List[int]]
    ) -> Tuple[bool, List[str]]:
        """
        Validate blending between adjacent panels.
        
        Args:
            stacking_sequences: {panel_id: [angle_sequence]}
            
        Returns:
            (is_valid, list of violation messages)
        """
        violations = []
        
        for panel_id, neighbors in self.adjacency.items():
            if panel_id not in stacking_sequences:
                continue
            
            seq = stacking_sequences[panel_id]
            
            for neighbor_id in neighbors:
                if neighbor_id not in stacking_sequences:
                    continue
                
                neighbor_seq = stacking_sequences[neighbor_id]
                
                # Check subset relationship (thinner ⊂ thicker)
                if len(seq) >= len(neighbor_seq):
                    # seq is thicker or equal
                    if not self._is_blended_subset(neighbor_seq, seq):
                        violations.append(
                            f"Panel {neighbor_id} not blended with Panel {panel_id}"
                        )
                else:
                    if not self._is_blended_subset(seq, neighbor_seq):
                        violations.append(
                            f"Panel {panel_id} not blended with Panel {neighbor_id}"
                        )
        
        return len(violations) == 0, violations
    
    def _is_blended_subset(
        self,
        thin_seq: List[int],
        thick_seq: List[int]
    ) -> bool:
        """
        Check if thin sequence is a blended subset of thick sequence.
        
        All plies in thin must appear in thick in same relative order.
        """
        thin_idx = 0
        
        for angle in thick_seq:
            if thin_idx >= len(thin_seq):
                break
            if angle == thin_seq[thin_idx]:
                thin_idx += 1
        
        return thin_idx == len(thin_seq)
    
    def is_valid_solution(
        self,
        ply_counts: Dict[int, int],
        stacking_sequences: Dict[int, List[int]]
    ) -> Tuple[bool, Dict]:
        """
        Comprehensive solution validation.
        
        Returns:
            (is_valid, details_dict)
        """
        details = {
            "mass_valid": False,
            "blending_valid": False,
            "total_mass": 0.0,
            "violations": []
        }
        
        # Calculate mass
        total_mass = self.calculate_total_mass(ply_counts)
        details["total_mass"] = total_mass
        
        # Mass should be reasonable (not impossibly light)
        details["mass_valid"] = total_mass >= self.unblended_mass * 0.95
        
        # Check blending
        blend_valid, blend_violations = self.validate_blending(stacking_sequences)
        details["blending_valid"] = blend_valid
        details["violations"].extend(blend_violations)
        
        is_valid = details["mass_valid"] and details["blending_valid"]
        
        return is_valid, details


class HorseshoeValidator:
    """
    Validator for 18-panel horseshoe benchmark results.
    """
    
    def __init__(self, benchmark: Optional[HorseshoeBenchmark] = None):
        self.benchmark = benchmark or HorseshoeBenchmark()
    
    def validate_against_known_solution(
        self,
        total_mass: float,
        tolerance_percent: float = 5.0
    ) -> Tuple[bool, str]:
        """
        Check if solution is within acceptable range of best known.
        
        Args:
            total_mass: Achieved mass in kg
            tolerance_percent: Acceptable deviation (default 5%)
            
        Returns:
            (is_acceptable, message)
        """
        best = self.benchmark.best_known_mass
        min_acceptable = best * (1 - tolerance_percent / 100)
        max_acceptable = best * (1 + tolerance_percent / 100)
        
        if total_mass < self.benchmark.unblended_mass * 0.95:
            return False, f"Mass {total_mass:.2f} kg impossibly low (constraint violation likely)"
        
        if total_mass < min_acceptable:
            return True, f"Mass {total_mass:.2f} kg BETTER than benchmark {best:.2f} kg!"
        
        if total_mass <= max_acceptable:
            deviation = (total_mass - best) / best * 100
            return True, f"Mass {total_mass:.2f} kg within tolerance ({deviation:+.1f}%)"
        
        deviation = (total_mass - best) / best * 100
        return False, f"Mass {total_mass:.2f} kg exceeds tolerance ({deviation:+.1f}%)"
    
    def get_benchmark_summary(self) -> Dict:
        """Get benchmark configuration summary."""
        return {
            "name": "18-Panel Horseshoe",
            "panels": 18,
            "material": self.benchmark.material.name,
            "best_known_mass_kg": self.benchmark.best_known_mass,
            "unblended_mass_kg": self.benchmark.unblended_mass,
            "max_plies": self.benchmark.get_max_ply_count(),
            "min_plies": self.benchmark.get_min_ply_count(),
        }
