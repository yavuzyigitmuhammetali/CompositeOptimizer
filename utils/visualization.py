import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from core.dna import PLY_0, PLY_90, PLY_45, PLY_M45

def plot_sst(sst_object, title="Stacking Sequence Table Optimization"):
    """
    Visualizes the SST (Stacking Sequence Table).
    """
    num_panels = sst_object.num_panels
    num_plies = sst_object.guide_ply_count

    # Create a 2D grid for plotting
    # We fill it with color codes.
    # 0=Red, 1=Blue, 2=Yellow, 3=Green, -1=Empty (Drop)
    grid = np.full((num_plies, num_panels), -1, dtype=int)

    for p in range(num_panels):
        mask = sst_object.panel_masks[p]
        # Where mask is True, fill with guide stack value
        # Where False, stays -1
        for i in range(num_plies):
            if mask[i]:
                grid[i, p] = sst_object.guide_stack[i]

    # Colors: [Drop, 0, 90, 45, -45]
    # Map -1->0, 0->1, 1->2, 2->3, 3->4
    plot_grid = grid + 1

    # Define Colormap
    # 0: White (Drop), 1: Red (0), 2: Blue (90), 3: Yellow (45), 4: Green (-45)
    cmap = ListedColormap(['#f0f0f0', '#ff4444', '#4444ff', '#eeee44', '#44cc44'])

    plt.figure(figsize=(num_panels * 1.5, num_plies * 0.2))
    plt.imshow(plot_grid, cmap=cmap, aspect='auto', vmin=0, vmax=4)

    # Grid lines
    plt.grid(which='major', axis='both', linestyle='-', color='k', linewidth=0.5)
    plt.xticks(range(num_panels), [f'Panel {i+1}' for i in range(num_panels)])
    plt.ylabel('Ply Index (0 = Surface)')
    plt.title(title)

    # Legend
    patches = [
        plt.Rectangle((0,0),1,1, color='#ff4444', label='0°'),
        plt.Rectangle((0,0),1,1, color='#4444ff', label='90°'),
        plt.Rectangle((0,0),1,1, color='#eeee44', label='+45°'),
        plt.Rectangle((0,0),1,1, color='#44cc44', label='-45°'),
        plt.Rectangle((0,0),1,1, color='#f0f0f0', label='Drop'),
    ]
    plt.legend(handles=patches, loc='upper right', bbox_to_anchor=(1.15, 1))

    plt.tight_layout()
    plt.show()
