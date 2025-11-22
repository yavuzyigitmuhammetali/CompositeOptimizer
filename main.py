import numpy as np
from core.rules import RuleConfig
from solver.ga_engine import GeneticOptimizer
from solver.drop_manager import DropManager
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
    print("\n[PHASE 2] Generating Global Blending (Automated Drop Logic)...")
    num_panels = 3
    sst = SST(num_panels=num_panels, guide_ply_count=total_plies)

    # Set Guide Laminate
    sst.guide_stack = best_stack

    # 3. Automate Drop-offs (The Missing Link Solved)
    # Define targets for each panel
    panel_targets = {
        0: total_plies,      # Root (Full)
        1: total_plies - 8,  # Mid
        2: total_plies - 16  # Tip
    }

    DropManager.optimize_sst_drops(sst, panel_targets)

    print("Automated Blending Generated. Panel Thicknesses:")
    print(f"Panel 1: {len(sst.get_panel_stack(0))} plies (Root)")
    print(f"Panel 2: {len(sst.get_panel_stack(1))} plies (Mid)")
    print(f"Panel 3: {len(sst.get_panel_stack(2))} plies (Tip)")

    # 4. Visualization
    print("\n[PHASE 3] Visualizing Results...")
    plot_sst(sst, title="Optimized Wing Skin: 58 -> 50 -> 42 Plies")

if __name__ == "__main__":
    main()
