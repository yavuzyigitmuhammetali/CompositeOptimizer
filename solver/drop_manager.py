import numpy as np
from core.sst import SST

class DropManager:
    """
    Automates the creation of drop-off patterns for multi-panel structures.
    Replaces manual inputs.
    """

    @staticmethod
    def optimize_sst_drops(sst: SST, panel_targets: dict):
        """
        Populates the SST panel masks based on target counts.
        :param sst: The SST object with a Master Laminate set.
        :param panel_targets: Dict {panel_idx: target_ply_count}
        """
        for p_idx, target in panel_targets.items():
            # Use the intelligent heuristic method
            mask = sst.generate_staggered_drop_mask(target)

            # Apply to SST
            # Note: SST stores masks as [num_panels, num_plies]
            sst.panel_masks[p_idx] = mask

        return sst
