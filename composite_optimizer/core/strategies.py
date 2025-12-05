from enum import Enum, auto


class DropStrategy(Enum):
    """
    Ply Drop Strategies for Composite Laminate Design.
    
    Each strategy optimizes drop locations based on different engineering goals.
    """
    
    INTERNAL_SYMMETRIC = auto()
    """
    Default Boeing/Airbus Standard Strategy.
    
    GOAL: Preserve outer surfaces by dropping internal plies.
    MATH: Penalty += Weight * Distance_From_MidPlane
          (Drops at center are cheap, drops near surface are expensive)
    
    Physical Rationale: Surface plies provide aerodynamic smoothness and
    protection. Internal drops are structurally preferred.
    """
    
    DISTRIBUTED = auto()
    """
    Industry-Standard Distributed/Homogenized Drop Strategy (Master-Ply Blending).
    
    GOAL: Distribute drops throughout thickness to preserve Bending Stiffness (D*)
          ratios and prevent warpage.
    
    KEY CONSTRAINT - "1-in-4 Rule":
      If Ply i is dropped at a panel interface, then Plies i-2, i-1, i+1, i+2
      MUST NOT be dropped at the same interface.
      Implementation: Sum(Drops[i-2 : i+3]) <= 1 (max 1 drop per 5-ply window)
    
    v4.2 SYMMETRIC PAIR DROPPING (HARD CONSTRAINT):
      If config.symmetry=True, enforces: E[p, i] == E[p, max_plies - 1 - i]
      This ensures if ply i is dropped, its mirror ply MUST also be dropped.
      The solver will find valid drop locations that satisfy both spacing AND symmetry.
    
    SURFACE PROTECTION:
      Always protects the outermost 2 plies on each surface.
    
    Physical Rationale: Clustered drops create stress concentrations and
    geometric discontinuities that can cause delamination and warpage.
    Distributed drops maintain smooth load transfer through the laminate.
    
    USE: High-performance aerospace structures where stiffness preservation,
         damage tolerance, and SYMMETRIC laminate are critical.
    """
