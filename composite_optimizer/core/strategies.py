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
    
    KEY CONSTRAINTS:
      - HARD GEOMETRIC SYMMETRY (non-negotiable):
        E[p, i] == E[p, max_plies - 1 - i]
        X[p, i] == X[p, max_plies - 1 - i]
        Ensures drop and angle symmetry even when spacing penalties apply.
      - "1-in-4 Rule" (SOFT penalty):
        Sum(Drops[i-2 : i+3]) penalized when > 1 (max 1 drop per 5-ply window).
        Spacing no longer overrides symmetry; penalties apply instead of hard blocks.
    
    SURFACE PROTECTION:
      Always protects the outermost 2 plies on each surface.
    
    Physical Rationale: Clustered drops create stress concentrations and
    geometric discontinuities that can cause delamination and warpage.
    Distributed drops maintain smooth load transfer through the laminate.
    
    USE: High-performance aerospace structures where stiffness preservation,
         damage tolerance, and SYMMETRIC laminate are critical.
    """
