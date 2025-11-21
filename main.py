import numpy as np
from core.rules import RuleConfig
from solver.ga_engine import GeneticOptimizer
from core.sst import SST
from utils.visualization import plot_sst
import time

def main():
    print("==================================================")
    print("   BOEING COMPOSITE OPTIMIZER - FLIGHT READY ✈️")
    print("==================================================")

    # 1. Define Problem (Wing Skin)
    # Root Panel (Thickest)
    target_counts = {0: 24, 90: 10, 45: 12, -45: 12} # Total 58
    total_plies = sum(target_counts.values())

    config = RuleConfig(
        symmetry_enforced=True,
        balance_enforced=True,
        max_contiguity=3,
        damtol_rule=True
    )

    print(f"\n[PHASE 1] Optimizing Master Laminate ({total_plies} plies)...")
    start_time = time.time()

    optimizer = GeneticOptimizer(target_counts, config, pop_size=100, mutation_rate=0.15)
    optimizer.initialize_population()

    # Run GA
    best_stack = optimizer.evolve(generations=100)

    duration = time.time() - start_time
    print(f"Optimization Complete in {duration:.2f}s")
    print(f"Best Fitness: {optimizer.calculate_fitness(best_stack):.4f}")

    # 2. Setup Global Structure (SST)
    print("\n[PHASE 2] Generating Global Blending (SST)...")
    num_panels = 3
    sst = SST(num_panels=num_panels, guide_ply_count=total_plies)

    # Set Guide Laminate
    sst.guide_stack = best_stack

    # 3. Apply Drop-offs (Simulating Panel 2 and 3)
    # Panel 1: Full Stack (Mask all True)
    sst.set_drop_pattern(0, range(total_plies))

    # Panel 2: Drop 8 plies (4 pairs)
    # We want to drop plies while keeping symmetry and spacing.
    # Simple heuristic: Drop indices [10, 20, 38, 48] (and their mirrors handled by logic)
    # For demo, we manually create a "Staggered Drop" pattern

    # Function to create a mask with drops
    def create_drop_mask(total, drop_indices):
        mask = np.ones(total, dtype=bool)
        # Enforce Symmetry in drops
        for idx in drop_indices:
            mask[idx] = False
            mask[total - 1 - idx] = False
        return np.where(mask)[0] # Return indices to keep

    # Panel 2 Drops: Remove 4 symmetric pairs (8 plies)
    # Strategy: Drop from "inside" (Core) to preserve Damtol
    # Midpoint is 29. Drop around 10, 15...
    drops_p2 = [5, 12, 18, 25] # Indices in first half
    keep_p2 = create_drop_mask(total_plies, drops_p2)
    sst.set_drop_pattern(1, keep_p2)

    # Panel 3: Drop 8 MORE plies (Total 16 dropped)
    # Add new drops to P2 drops
    drops_p3 = drops_p2 + [8, 15, 22, 28]
    keep_p3 = create_drop_mask(total_plies, drops_p3)
    sst.set_drop_pattern(2, keep_p3)

    print("Blending Generated. Panel Thicknesses:")
    print(f"Panel 1: {len(sst.get_panel_stack(0))} plies (Root)")
    print(f"Panel 2: {len(sst.get_panel_stack(1))} plies (Mid)")
    print(f"Panel 3: {len(sst.get_panel_stack(2))} plies (Tip)")

    # 4. Visualization
    print("\n[PHASE 3] Visualizing Results...")
    plot_sst(sst, title="Optimized Wing Skin: 58 -> 50 -> 42 Plies")

if __name__ == "__main__":
    main()
