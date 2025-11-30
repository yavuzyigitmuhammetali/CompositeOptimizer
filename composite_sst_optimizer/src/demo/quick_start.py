"""
Quick Start Demo - Shows basic usage of Composite SST Optimizer.

Run with: python -m src.demo.quick_start
"""
from ..api.facade import CompositeOptimizer


def main():
    print("=" * 60)
    print("COMPOSITE SST OPTIMIZER - QUICK START DEMO")
    print("=" * 60)
    
    # 1. Create optimizer
    print("\n1. Creating optimizer...")
    optimizer = CompositeOptimizer()
    
    # 2. Setup panels (5 panels, decreasing thickness)
    print("\n2. Setting up panels...")
    optimizer.setup_panels([20, 18, 16, 14, 12])
    print("   Panels: 20 → 18 → 16 → 14 → 12 plies")
    
    # 3. Run optimization for 50 generations
    print("\n3. Running optimization (50 generations)...")
    print("-" * 60)
    
    for progress in optimizer.optimize():
        # Print every 10th generation
        if progress.generation % 10 == 0:
            print(f"   Gen {progress.generation:>3}: "
                  f"Fitness={progress.best_fitness:>7.2f}, "
                  f"Feasible={progress.feasible_ratio*100:>5.1f}%")
        
        # Stop after 50 generations
        if progress.generation >= 50:
            optimizer.stop()
            break
    
    print("-" * 60)
    
    # 4. Get results
    print("\n4. Results:")
    sst = optimizer.get_best_sst()
    
    if sst:
        print(f"   Best Fitness: {optimizer.get_best_fitness():.2f}")
        print(f"   SST Dimensions: {sst.rows} plies × {sst.cols} panels")
        
        # Show laminate notations
        from ..core.sst import SSTExporter
        exporter = SSTExporter()
        notations = exporter.to_laminate_notations(sst)
        
        print("\n   Laminate Notations:")
        for panel_idx, notation in notations.items():
            print(f"   Panel {panel_idx}: {notation}")
    
    # 5. Validate
    print("\n5. Validation:")
    validation = optimizer.validate()
    print(f"   Valid: {validation['valid']}")
    print(f"   Errors: {validation['errors']}, Warnings: {validation['warnings']}")
    
    # 6. Export
    print("\n6. Export to output_demo.json")
    optimizer.export("output_demo.json")
    
    print("\n" + "=" * 60)
    print("DEMO COMPLETE!")
    print("=" * 60)


if __name__ == "__main__":
    main()
