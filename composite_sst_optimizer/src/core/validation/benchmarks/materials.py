"""
Material property database for composite validation.

Contains verified material properties from aerospace standards.
"""
from dataclasses import dataclass
from typing import Dict, Optional
import numpy as np


@dataclass(frozen=True)
class MaterialProperties:
    """Composite material properties."""
    name: str
    E1: float        # Longitudinal modulus (Pa)
    E2: float        # Transverse modulus (Pa)
    G12: float       # Shear modulus (Pa)
    nu12: float      # Poisson's ratio
    ply_thickness: float  # Single ply thickness (m)
    density: float   # Density (kg/m³)
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "E1": self.E1,
            "E2": self.E2,
            "G12": self.G12,
            "nu12": self.nu12,
            "ply_thickness": self.ply_thickness,
            "density": self.density
        }


# Standard aerospace materials
IM7_8552 = MaterialProperties(
    name="IM7/8552",
    E1=127.59e9,      # 127.59 GPa (18.5 Msi)
    E2=13.03e9,       # 13.03 GPa (1.89 Msi)
    G12=6.41e9,       # 6.41 GPa (0.93 Msi)
    nu12=0.30,
    ply_thickness=0.127e-3,  # 0.127 mm (0.005 in)
    density=1580.0    # kg/m³
)

AS4_3501_6 = MaterialProperties(
    name="AS4/3501-6",
    E1=141.0e9,       # 141 GPa (20.5 Msi)
    E2=9.03e9,        # 9.03 GPa (1.31 Msi)
    G12=4.27e9,       # 4.27 GPa (0.62 Msi)
    nu12=0.28,
    ply_thickness=0.1905e-3,  # 0.1905 mm (0.0075 in)
    density=1580.0
)

T300_914 = MaterialProperties(
    name="T300/914",
    E1=138.0e9,
    E2=9.0e9,
    G12=5.2e9,
    nu12=0.30,
    ply_thickness=0.125e-3,
    density=1550.0
)

# Default benchmark material
BENCHMARK_MATERIAL = IM7_8552


class MaterialDatabase:
    """Database of validated material properties."""
    
    _materials: Dict[str, MaterialProperties] = {
        "IM7/8552": IM7_8552,
        "AS4/3501-6": AS4_3501_6,
        "T300/914": T300_914,
    }
    
    @classmethod
    def get(cls, name: str) -> Optional[MaterialProperties]:
        """Get material by name."""
        return cls._materials.get(name)
    
    @classmethod
    def list_materials(cls) -> list:
        """List available materials."""
        return list(cls._materials.keys())
    
    @classmethod
    def add(cls, material: MaterialProperties) -> None:
        """Add custom material."""
        cls._materials[material.name] = material
