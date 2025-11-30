"""
Advanced Example - Demonstrates full capabilities.

Run with: python -m src.demo.advanced_example
"""
from ..api.facade import CompositeOptimizer, OptimizationMode


def main():
    print("=" * 60)
    print("COMPOSITE SST OPTIMIZER - ADVANCED EXAMPLE")
    print("=" * 60)
    
    # Create optimizer with custom settings
    optimizer = CompositeOptimizer()
    
    # Custom optimization settings
    optimizer.settings.population_size = 150
    optimizer.settings.mutation_rate = 0.20
    optimizer.settings.stagnation_threshold = 50
    
    # Custom rule settings
    optimizer.rules.max_contiguous = 3  # Stricter than default 4
    optimizer.rules.max_simultaneous_drops = 2
    
    # Setup panels
    optimizer.setup_panels(
        ply_counts=[24, 22, 20, 18, 16, 14],
        names=["Root", "Mid1", "Mid2", "Mid3", "Mid4", "Tip"]
    )
    
    # Lock surface plies to ±45 (common for damage tolerance)
    optimizer.lock_position(0, 0, 45)   # Top surface: +45
    optimizer.lock_position(1, 0, -45)  # Second ply: -45
    
    print("\nConfiguration:")
    print(f"  Population: {optimizer.settings.population_size}")
    print(f"  Mutation Rate: {optimizer.settings.mutation_rate}")
    print(f"  Max Contiguous: {optimizer.rules.max_contiguous}")
    print(f"  Mode: {optimizer.mode.name}")
    
    # Track improvements
    improvements = []
    
    def on_improvement(sst, fitness):
        improvements.append(fitness)
        print(f"  ★ New best: {fitness:.2f}")
    
    optimizer.on_improvement(on_improvement)
    
    # Run optimization
    print("\nRunning optimization...")
    print("-" * 60)
    
    target_fitness = 800
    max_generations = 200
    
    for progress in optimizer.optimize():
        # Detailed progress every 25 generations
        if progress.generation % 25 == 0:
            print(f"Gen {progress.generation:>4} | "
                  f"Best: {progress.best_fitness:>7.2f} | "
                  f"Avg: {progress.average_fitness:>7.2f} | "
                  f"Strategy: {progress.strategy}")
        
        # Stop conditions
        if progress.generation >= max_generations:
            print(f"\nReached {max_generations} generations.")
            optimizer.stop()
            break
        
        if progress.best_fitness >= target_fitness:
            print(f"\nTarget fitness {target_fitness} achieved!")
            optimizer.stop()
            break
    
    print("-" * 60)
    
    # Results
    print(f"\nTotal improvements: {len(improvements)}")
    print(f"Final fitness: {optimizer.get_best_fitness():.2f}")
    
    # Full summary
    optimizer.print_summary()
    
    # Export multiple formats
    optimizer.export("advanced_output.json")
    optimizer.export("advanced_output.csv")
    optimizer.export("advanced_output.txt")
    
    print("\nExported to: advanced_output.json, .csv, .txt")


if __name__ == "__main__":
    main()
