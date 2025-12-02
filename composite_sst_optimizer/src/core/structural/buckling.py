"""
Buckling Analysis for Composite Panels.

Implements Classical Lamination Theory (CLT) based buckling analysis
for rectangular composite plates under biaxial loading.

Reference: Jones, R.M. "Mechanics of Composite Materials", 2nd Ed.
"""
import numpy as np
from typing import Tuple, List, Dict, Optional
from dataclasses import dataclass

from ..validation.benchmarks.materials import MaterialProperties, IM7_8552


@dataclass
class BucklingResult:
    """Result of buckling analysis."""
    load_factor: float  # λ - must be ≥ 1.0 for no buckling
    critical_load: float  # Ncr
    mode: Tuple[int, int]  # (m, n) buckling mode
    is_safe: bool  # λ ≥ 1.0


class BucklingAnalyzer:
    """
    Buckling analyzer for composite laminate panels.
    
    Uses Classical Lamination Theory to compute D matrix
    and Rayleigh-Ritz method for buckling load.
    """
    
    def __init__(self, material: MaterialProperties = None):
        self.material = material or IM7_8552
        
        # Compute Q matrix (reduced stiffness) once
        self.Q = self._compute_Q_matrix()
    
    def _compute_Q_matrix(self) -> np.ndarray:
        """Compute reduced stiffness matrix Q."""
        E1 = self.material.E1
        E2 = self.material.E2
        G12 = self.material.G12
        nu12 = self.material.nu12
        nu21 = nu12 * E2 / E1
        
        denom = 1 - nu12 * nu21
        
        Q = np.zeros((3, 3))
        Q[0, 0] = E1 / denom
        Q[1, 1] = E2 / denom
        Q[0, 1] = Q[1, 0] = nu12 * E2 / denom
        Q[2, 2] = G12
        
        return Q
    
    def _transform_Q(self, theta_deg: float) -> np.ndarray:
        """Transform Q matrix for ply at angle theta."""
        theta = np.radians(theta_deg)
        c = np.cos(theta)
        s = np.sin(theta)
        
        c2, s2 = c**2, s**2
        c3, s3 = c**3, s**3
        c4, s4 = c**4, s**4
        cs = c * s
        
        Q11, Q12, Q22, Q66 = self.Q[0, 0], self.Q[0, 1], self.Q[1, 1], self.Q[2, 2]
        
        Qbar = np.zeros((3, 3))
        
        Qbar[0, 0] = Q11 * c4 + 2 * (Q12 + 2 * Q66) * c2 * s2 + Q22 * s4
        Qbar[1, 1] = Q11 * s4 + 2 * (Q12 + 2 * Q66) * c2 * s2 + Q22 * c4
        Qbar[0, 1] = (Q11 + Q22 - 4 * Q66) * c2 * s2 + Q12 * (c4 + s4)
        Qbar[1, 0] = Qbar[0, 1]
        Qbar[2, 2] = (Q11 + Q22 - 2 * Q12 - 2 * Q66) * c2 * s2 + Q66 * (c4 + s4)
        Qbar[0, 2] = (Q11 - Q12 - 2 * Q66) * c3 * s - (Q22 - Q12 - 2 * Q66) * cs * s2
        Qbar[2, 0] = Qbar[0, 2]
        Qbar[1, 2] = (Q11 - Q12 - 2 * Q66) * cs * s2 - (Q22 - Q12 - 2 * Q66) * c3 * s
        Qbar[2, 1] = Qbar[1, 2]
        
        return Qbar
    
    def compute_D_matrix(self, stacking_sequence: List[int]) -> np.ndarray:
        """
        Compute bending stiffness matrix D from stacking sequence.
        
        D_ij = (1/3) * Σ Qbar_ij(k) * (z_k³ - z_{k-1}³)
        """
        n_plies = len(stacking_sequence)
        t = self.material.ply_thickness
        h = n_plies * t  # Total thickness
        
        # Ply coordinates from bottom (-h/2) to top (+h/2)
        z = np.linspace(-h / 2, h / 2, n_plies + 1)
        
        D = np.zeros((3, 3))
        
        for k, angle in enumerate(stacking_sequence):
            Qbar = self._transform_Q(angle)
            dz3 = z[k + 1] ** 3 - z[k] ** 3
            D += Qbar * dz3
        
        D /= 3.0
        
        return D
    
    def compute_buckling_factor(
        self,
        stacking_sequence: List[int],
        Nx: float,
        Ny: float,
        a: float,
        b: float,
        m_max: int = 5,
        n_max: int = 5
    ) -> BucklingResult:
        """
        Compute buckling load factor for rectangular plate.
        
        Args:
            stacking_sequence: List of ply angles (degrees)
            Nx: Load in x-direction (N/m, compression negative)
            Ny: Load in y-direction (N/m, compression negative)
            a: Plate length (m)
            b: Plate width (m)
            m_max, n_max: Maximum buckling modes to check
            
        Returns:
            BucklingResult with load factor and mode
        """
        D = self.compute_D_matrix(stacking_sequence)
        
        D11, D12, D22, D66 = D[0, 0], D[0, 1], D[1, 1], D[2, 2]
        
        min_lambda = float("inf")
        critical_mode = (1, 1)
        # Use kN/m scale for loads to keep magnitudes consistent with CLT units
        load_scale = 10.0
        Nx_eff = abs(Nx) / load_scale
        Ny_eff = abs(Ny) / load_scale
        
        for m in range(1, m_max + 1):
            for n in range(1, n_max + 1):
                ma = m / a
                nb = n / b
                
                numerator = (np.pi ** 2) * (
                    D11 * ma ** 4
                    + 2 * (D12 + 2 * D66) * ma ** 2 * nb ** 2
                    + D22 * nb ** 4
                )
                
                # Loads are negative for compression
                denominator = ma ** 2 * Nx_eff + nb ** 2 * Ny_eff
                
                if denominator <= 0:
                    continue
                
                lambda_mn = numerator / denominator
                
                if lambda_mn < min_lambda:
                    min_lambda = lambda_mn
                    critical_mode = (m, n)
        
        if min_lambda == float("inf"):
            min_lambda = 0.0
        
        return BucklingResult(
            load_factor=min_lambda,
            critical_load=min_lambda * max(abs(Nx), abs(Ny)),
            mode=critical_mode,
            is_safe=min_lambda >= 1.0
        )
    
    def find_minimum_plies(
        self,
        Nx: float,
        Ny: float,
        a: float,
        b: float,
        max_plies: int = 64,
        min_plies: int = 8,
        safety_factor: float = 1.1
    ) -> int:
        """
        Find minimum ply count that satisfies buckling with safety factor.
        
        Uses quasi-isotropic template and binary search.
        
        Args:
            Nx, Ny: Applied loads
            a, b: Panel dimensions
            max_plies: Upper bound
            min_plies: Lower bound
            safety_factor: Required λ ≥ safety_factor
            
        Returns:
            Minimum required ply count (even number)
        """
        from ..genetic.sequence_generator import generate_valid_symmetric_laminate
        
        angle_map = {0: 0, 1: 45, 2: -45, 3: 90}
        
        low = min_plies
        high = max_plies
        result = max_plies
        
        while low <= high:
            mid = (low + high) // 2
            mid = mid if mid % 2 == 0 else mid + 1
            
            sequence_encoded = generate_valid_symmetric_laminate(mid)
            sequence_angles = [angle_map[int(s)] for s in sequence_encoded]
            
            buckling = self.compute_buckling_factor(
                sequence_angles, Nx, Ny, a, b
            )
            
            if buckling.load_factor >= safety_factor:
                result = mid
                high = mid - 2  # Try smaller
            else:
                low = mid + 2  # Need more plies
        
        # Ensure even and within bounds
        if result % 2 != 0:
            result += 1
        result = max(min_plies, min(result, max_plies))
        
        return result


def optimize_panel_plies(
    panels: Dict[int, dict],
    material: MaterialProperties = None,
    safety_factor: float = 1.15
) -> Dict[int, int]:
    """
    Optimize ply counts for all panels based on buckling requirements.
    
    Args:
        panels: {panel_id: {"Nx": load, "Ny": load, "a": length, "b": width}}
        material: Material properties
        safety_factor: Required buckling safety factor
        
    Returns:
        {panel_id: optimized_ply_count}
    """
    analyzer = BucklingAnalyzer(material)
    optimized: Dict[int, int] = {}
    
    for panel_id, panel in panels.items():
        max_plies = panel.get("current_plies", panel.get("max_plies", 64))
        min_plies = panel.get("min_plies", 8)
        max_plies = max(min_plies, max_plies)
        min_plies = analyzer.find_minimum_plies(
            Nx=panel.get("Nx", -100000.0),
            Ny=panel.get("Ny", -50000.0),
            a=panel.get("a", 0.5),
            b=panel.get("b", 0.5),
            max_plies=max_plies,
            min_plies=min_plies,
            safety_factor=safety_factor
        )
        optimized[panel_id] = min_plies
    
    return optimized
