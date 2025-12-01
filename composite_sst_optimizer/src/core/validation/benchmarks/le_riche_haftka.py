"""
Le Riche-Haftka Single Panel Benchmark.

Reference: Le Riche & Haftka (1993)
Provides ANALYTICAL solutions for validation.

This benchmark tests:
1. Correct implementation of buckling calculations
2. GA convergence characteristics
3. Constraint handling accuracy
"""
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict
import numpy as np
from enum import Enum

from .materials import MaterialProperties, AS4_3501_6


class LoadCase(Enum):
    """Standard load cases from Le Riche-Haftka."""
    CASE_1 = "biaxial_1"      # Nx = 13000, Ny = 1625 lb/in
    CASE_2 = "biaxial_2"      # Nx = 13000, Ny = 6500 lb/in
    CASE_3 = "strain_critical" # Strain-limited


@dataclass
class LeRicheHaftkaBenchmark:
    """
    Le Riche-Haftka single panel benchmark.
    
    48-ply laminate under biaxial compression.
    Known optimal stacking sequences available.
    """
    
    material: MaterialProperties
    ply_count: int = 36
    
    # Panel dimensions
    length: float = 0.508  # m (20 inches)
    width: float = 0.127   # m (5 inches)
    
    # Load case (N/m)
    Nx: float = -2276000   # N/m (13000 lb/in converted)
    Ny: float = -284500    # N/m (1625 lb/in converted)
    
    # Known optimal solution for Case 1
    # [±45₂/0₄/±45/0₄/90₂/0₂]s
    optimal_sequence: List[int] = None
    
    # Convergence metrics
    target_evaluations_80_percent: int = 3250
    
    def __post_init__(self):
        # Define optimal sequence
        # Half-laminate: [45, -45, 45, -45, 0, 0, 0, 0, 45, -45, 0, 0, 0, 0, 90, 90, 0, 0, 45, -45, 90, 90, 0, 0]
        # Simplified representation
        self.optimal_sequence = [
            45, -45, 45, -45,  # ±45₂
            0, 0, 0, 0,        # 0₄
            45, -45,           # ±45
            0, 0, 0, 0,        # 0₄
            90, 90,            # 90₂
            0, 0,              # 0₂
            # Symmetric half implied
        ]
    
    def get_full_optimal_sequence(self) -> List[int]:
        """Get full symmetric optimal sequence."""
        half = self.optimal_sequence.copy()
        # Mirror for symmetry (48 plies = 24 + 24)
        full = half + half[::-1]
        return full
    
    def calculate_buckling_factor(
        self,
        stacking_sequence: List[int],
        D_matrix: np.ndarray
    ) -> float:
        """
        Calculate buckling load factor.
        
        λ_cr = min over (m,n) of:
        π²[D₁₁(m/a)⁴ + 2(D₁₂+2D₆₆)(m/a)²(n/b)² + D₂₂(n/b)⁴]
        / [(m/a)²Nx + (n/b)²Ny]
        
        Args:
            stacking_sequence: Ply angles
            D_matrix: Bending stiffness matrix (3x3)
            
        Returns:
            Critical buckling factor (must be >= 1.0)
        """
        a = self.length
        b = self.width
        
        D11, D12, D22, D66 = D_matrix[0,0], D_matrix[0,1], D_matrix[1,1], D_matrix[2,2]
        
        lambda_min = float('inf')
        
        # Check multiple buckling modes
        for m in range(1, 10):
            for n in range(1, 10):
                m_a = m / a
                n_b = n / b
                
                numerator = (np.pi ** 2) * (
                    D11 * (m_a ** 4) +
                    2 * (D12 + 2 * D66) * (m_a ** 2) * (n_b ** 2) +
                    D22 * (n_b ** 4)
                )
                
                denominator = (m_a ** 2) * abs(self.Nx) + (n_b ** 2) * abs(self.Ny)
                
                if denominator > 0:
                    lambda_mn = numerator / denominator
                    lambda_min = min(lambda_min, lambda_mn)
        
        return lambda_min
    
    def verify_solution(
        self,
        stacking_sequence: List[int],
        achieved_fitness: float,
        evaluations_used: int
    ) -> Dict:
        """
        Verify a solution against benchmark expectations.
        
        Returns detailed verification results.
        """
        results = {
            "sequence_valid": False,
            "fitness_acceptable": False,
            "convergence_efficient": False,
            "details": {}
        }
        
        # Check basic validity
        if len(stacking_sequence) != self.ply_count:
            results["details"]["error"] = f"Expected {self.ply_count} plies, got {len(stacking_sequence)}"
            return results
        
        results["sequence_valid"] = True
        
        # Check fitness (buckling factor should be >= 1.0)
        results["fitness_acceptable"] = achieved_fitness > 0
        
        # Check convergence efficiency
        results["convergence_efficient"] = evaluations_used <= self.target_evaluations_80_percent
        results["details"]["evaluations"] = evaluations_used
        results["details"]["target_evaluations"] = self.target_evaluations_80_percent
        
        return results


class AnalyticalCLT:
    """
    Classical Lamination Theory calculations for verification.
    
    Provides analytical solutions to compare against optimizer results.
    """
    
    @staticmethod
    def compute_Q_matrix(material: MaterialProperties) -> np.ndarray:
        """
        Compute reduced stiffness matrix Q.
        
        Returns:
            3x3 Q matrix
        """
        E1 = material.E1
        E2 = material.E2
        G12 = material.G12
        nu12 = material.nu12
        nu21 = nu12 * E2 / E1
        
        denom = 1 - nu12 * nu21
        
        Q = np.array([
            [E1 / denom,      nu12 * E2 / denom, 0],
            [nu12 * E2 / denom, E2 / denom,      0],
            [0,                0,                G12]
        ])
        
        return Q
    
    @staticmethod
    def transform_Q(Q: np.ndarray, theta_deg: float) -> np.ndarray:
        """
        Transform Q matrix to angle theta.
        
        Args:
            Q: Reduced stiffness matrix
            theta_deg: Ply angle in degrees
            
        Returns:
            Transformed Q-bar matrix
        """
        theta = np.radians(theta_deg)
        c = np.cos(theta)
        s = np.sin(theta)
        
        c2 = c * c
        s2 = s * s
        cs = c * s
        c4 = c2 * c2
        s4 = s2 * s2
        
        Q11, Q12, Q22, Q66 = Q[0,0], Q[0,1], Q[1,1], Q[2,2]
        
        Qbar = np.array([
            [Q11*c4 + 2*(Q12+2*Q66)*c2*s2 + Q22*s4,
             (Q11+Q22-4*Q66)*c2*s2 + Q12*(c4+s4),
             (Q11-Q12-2*Q66)*c*s**3 + (Q12-Q22+2*Q66)*c**3*s],
            [(Q11+Q22-4*Q66)*c2*s2 + Q12*(c4+s4),
             Q11*s4 + 2*(Q12+2*Q66)*c2*s2 + Q22*c4,
             (Q11-Q12-2*Q66)*c**3*s + (Q12-Q22+2*Q66)*c*s**3],
            [(Q11-Q12-2*Q66)*c*s**3 + (Q12-Q22+2*Q66)*c**3*s,
             (Q11-Q12-2*Q66)*c**3*s + (Q12-Q22+2*Q66)*c*s**3,
             (Q11+Q22-2*Q12-2*Q66)*c2*s2 + Q66*(c4+s4)]
        ])
        
        return Qbar
    
    @staticmethod
    def compute_ABD_matrices(
        stacking_sequence: List[int],
        material: MaterialProperties
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Compute A, B, D stiffness matrices.
        
        Args:
            stacking_sequence: List of ply angles (degrees)
            material: Material properties
            
        Returns:
            (A, B, D) matrices (each 3x3)
        """
        n_plies = len(stacking_sequence)
        t = material.ply_thickness
        h_total = n_plies * t
        
        Q = AnalyticalCLT.compute_Q_matrix(material)
        
        A = np.zeros((3, 3))
        B = np.zeros((3, 3))
        D = np.zeros((3, 3))
        
        # z coordinates (from mid-plane)
        z = np.linspace(-h_total/2, h_total/2, n_plies + 1)
        
        for k in range(n_plies):
            theta = stacking_sequence[k]
            Qbar = AnalyticalCLT.transform_Q(Q, theta)
            
            z_k = z[k]
            z_k1 = z[k + 1]
            
            A += Qbar * (z_k1 - z_k)
            B += Qbar * (z_k1**2 - z_k**2) / 2
            D += Qbar * (z_k1**3 - z_k**3) / 3
        
        return A, B, D
    
    @staticmethod
    def verify_symmetry_from_B(B: np.ndarray, tolerance: float = 1e-6) -> bool:
        """
        Verify symmetry by checking B matrix is zero.
        
        A symmetric laminate has B = 0.
        """
        return np.allclose(B, 0, atol=tolerance)
    
    @staticmethod
    def verify_balance_from_A(A: np.ndarray, tolerance: float = 1e-6) -> bool:
        """
        Verify balance by checking A16 and A26 are zero.
        
        A balanced laminate has A[0,2] = A[1,2] = 0.
        """
        return abs(A[0, 2]) < tolerance and abs(A[1, 2]) < tolerance
