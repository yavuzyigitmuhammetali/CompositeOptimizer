"""
SST export utilities.

Exports SST to various formats for use and visualization.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any, Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from ..models.sst import SST


class SSTExporter:
    """
    Exports SST to various formats.
    
    Supported formats:
    - JSON: Full SST data
    - CSV: Matrix format
    - Text: Human-readable
    - Laminate notation: Standard notation per panel
    """

    def to_json(self, sst: "SST") -> str:
        """Export SST to JSON format."""
        data: Dict[str, Any] = {
            "metadata": {"rows": sst.rows, "cols": sst.cols, "fitness": sst.fitness, "generation": sst.generation_found},
            "panels": [],
            "matrix": [],
            "drops": [],
        }

        for panel in sst.panel_set:
            data["panels"].append({"index": panel.index, "ply_count": panel.ply_count})

        for ply_idx in range(sst.rows):
            row_data = []
            for panel_idx in range(sst.cols):
                cell = sst.get_cell(ply_idx, panel_idx)
                row_data.append({"angle": cell.angle.value if cell.angle else None, "is_dropped": cell.is_dropped})
            data["matrix"].append(row_data)

        for drop in sst.drop_sequence:
            data["drops"].append(
                {
                    "ply_index": drop.ply_index,
                    "from_panel": drop.from_panel,
                    "to_panel": drop.to_panel,
                    "drop_rank": drop.drop_rank,
                }
            )

        return json.dumps(data, indent=2)

    def to_csv(self, sst: "SST") -> str:
        """Export SST matrix to CSV format."""
        output = StringIO()
        writer = csv.writer(output)

        header = ["Ply"] + [f"Panel_{i}" for i in range(sst.cols)]
        writer.writerow(header)

        for ply_idx in range(sst.rows):
            row = [ply_idx]
            for panel_idx in range(sst.cols):
                cell = sst.get_cell(ply_idx, panel_idx)
                if cell.is_dropped:
                    row.append("DROP")
                else:
                    row.append(cell.angle.value)
            writer.writerow(row)

        return output.getvalue()

    def to_text(self, sst: "SST") -> str:
        """Export SST as human-readable text."""
        lines: list[str] = []

        lines.append("=" * 60)
        lines.append("STACKING SEQUENCE TABLE (SST)")
        lines.append("=" * 60)
        lines.append("")

        lines.append("Panel Configuration:")
        for panel in sst.panel_set:
            lines.append(f"  Panel {panel.index}: {panel.ply_count} plies")
        lines.append("")

        lines.append("SST Matrix:")
        lines.append(sst.to_string())
        lines.append("")

        lines.append("Laminate Notations:")
        for panel_idx in range(sst.cols):
            laminate = sst.get_panel_laminate(panel_idx)
            lines.append(f"  Panel {panel_idx}: {laminate.to_notation()}")
        lines.append("")

        lines.append("Statistics:")
        fitness_value = sst.fitness if sst.fitness is not None else 0.0
        lines.append(f"  Fitness: {fitness_value:.2f}")
        lines.append(f"  Total Drops: {len(sst.drop_sequence)}")
        lines.append(f"  Generation Found: {sst.generation_found}")

        return "\n".join(lines)

    def to_laminate_notations(self, sst: "SST") -> Dict[int, str]:
        """Export as laminate notation per panel."""
        notations: Dict[int, str] = {}

        for panel_idx in range(sst.cols):
            laminate = sst.get_panel_laminate(panel_idx)
            notations[panel_idx] = laminate.to_notation()

        return notations

    def save_json(self, sst: "SST", path: str) -> None:
        """Save SST to JSON file."""
        Path(path).write_text(self.to_json(sst))

    def save_csv(self, sst: "SST", path: str) -> None:
        """Save SST to CSV file."""
        Path(path).write_text(self.to_csv(sst))

    def save_text(self, sst: "SST", path: str) -> None:
        """Save SST to text file."""
        Path(path).write_text(self.to_text(sst))


class SSTImporter:
    """Imports SST from saved formats."""

    def from_json(self, json_str: str, panel_set) -> "SST":
        """Import SST from JSON string."""
        from ..constants import Angle, CellState
        from ..models.laminate import Laminate
        from ..models.sst import SST

        data = json.loads(json_str)

        guide_angles = []
        for row in data["matrix"]:
            cell_data = row[0]
            if cell_data["angle"] is not None:
                guide_angles.append(cell_data["angle"])

        guide_laminate = Laminate.from_angles(guide_angles)

        sst = SST(guide_laminate=guide_laminate, panel_set=panel_set)

        for ply_idx, row in enumerate(data["matrix"]):
            for panel_idx, cell_data in enumerate(row):
                angle = Angle(cell_data["angle"]) if cell_data["angle"] is not None else None
                state = CellState.DROP if cell_data["is_dropped"] else CellState.FREE
                sst.set_cell(ply_idx, panel_idx, angle, state)

        sst.fitness = data["metadata"]["fitness"]
        sst.generation_found = data["metadata"]["generation"]

        return sst
