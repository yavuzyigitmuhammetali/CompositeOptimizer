"""
Command Line Interface for Composite SST Optimizer.

Usage:
    python -m composite_sst_optimizer optimize --panels 20,18,16,14,12 --generations 500
    python -m composite_sst_optimizer validate input.json
    python -m composite_sst_optimizer export input.json output.csv
"""
from __future__ import annotations

import argparse
import sys
import json
import time
from typing import List, Optional

from ..api.facade import CompositeOptimizer, QuickOptimizer


def parse_panels(panels_str: str) -> List[int]:
    """Parse comma-separated panel ply counts."""
    try:
        return [int(p.strip()) for p in panels_str.split(",")]
    except ValueError:
        raise ValueError(f"Invalid panel format: {panels_str}. Use comma-separated integers.")


def cli_optimize(args: argparse.Namespace) -> int:
    """Run optimization from CLI."""
    print("=" * 60)
    print("COMPOSITE SST OPTIMIZER")
    print("=" * 60)
    
    # Parse panels
    try:
        ply_counts = parse_panels(args.panels)
    except ValueError as e:
        print(f"Error: {e}")
        return 1
    
    print(f"\nPanel Configuration: {ply_counts}")
    print(f"Generations: {args.generations}")
    print(f"Population: {args.population}")
    print("")
    
    # Create optimizer
    optimizer = CompositeOptimizer()
    optimizer.setup_panels(ply_counts)
    
    # Apply settings
    optimizer.settings.population_size = args.population
    optimizer.settings.mutation_rate = args.mutation_rate
    
    if args.verbose:
        optimizer.on_progress(lambda p: print(p))
    
    # Run optimization
    print("Starting optimization (Ctrl+C to stop)...")
    print("-" * 60)
    
    start_time = time.time()
    
    try:
        for progress in optimizer.optimize():
            # Print periodic updates
            if progress.generation % 10 == 0 or progress.is_improved:
                if not args.verbose:
                    print(f"Gen {progress.generation:>5}: Best={progress.best_fitness:>8.2f}, "
                          f"Feasible={progress.feasible_ratio*100:>5.1f}%")
            
            # Check stopping conditions
            if progress.generation >= args.generations:
                optimizer.stop()
                break
            
            if args.target_fitness and progress.best_fitness >= args.target_fitness:
                print(f"\nTarget fitness {args.target_fitness} reached!")
                optimizer.stop()
                break
                
    except KeyboardInterrupt:
        print("\n\nOptimization stopped by user.")
        optimizer.stop()
    
    elapsed = time.time() - start_time
    
    # Results
    print("-" * 60)
    print(f"\nOptimization completed in {elapsed:.1f} seconds")
    optimizer.print_summary()
    
    # Export if requested
    if args.output:
        optimizer.export(args.output)
    
    return 0


def cli_validate(args: argparse.Namespace) -> int:
    """Validate an SST file."""
    from ..core.sst import SSTImporter, SSTValidator
    from ..core.rules import RuleEngine
    from ..core.models.panel import Panel, PanelSet
    
    try:
        with open(args.input, 'r') as f:
            data = json.load(f)
        
        # Create panel set from data
        panels = [Panel(index=p["index"], ply_count=p["ply_count"]) 
                  for p in data["panels"]]
        panel_set = PanelSet(panels=panels)
        
        # Import SST
        importer = SSTImporter()
        sst = importer.from_json(json.dumps(data), panel_set)
        
        # Validate
        rule_engine = RuleEngine()
        validator = SSTValidator(rule_engine)
        result = validator.validate(sst)
        
        print(f"\nValidation Result: {'PASS' if result.is_valid else 'FAIL'}")
        print(f"Errors: {result.error_count}")
        print(f"Warnings: {result.warning_count}")
        print(f"Score: {result.sst_score:.2f}")
        
        if result.issues:
            print("\nIssues:")
            for issue in result.issues[:20]:
                print(f"  - {issue}")
        
        return 0 if result.is_valid else 1
        
    except Exception as e:
        print(f"Error: {e}")
        return 1


def cli_export(args: argparse.Namespace) -> int:
    """Convert SST between formats."""
    from ..core.sst import SSTImporter, SSTExporter
    from ..core.models.panel import Panel, PanelSet
    from pathlib import Path
    
    try:
        with open(args.input, 'r') as f:
            data = json.load(f)
        
        panels = [Panel(index=p["index"], ply_count=p["ply_count"]) 
                  for p in data["panels"]]
        panel_set = PanelSet(panels=panels)
        
        importer = SSTImporter()
        sst = importer.from_json(json.dumps(data), panel_set)
        
        exporter = SSTExporter()
        ext = Path(args.output).suffix.lower()
        
        if ext == ".csv":
            exporter.save_csv(sst, args.output)
        elif ext == ".txt":
            exporter.save_text(sst, args.output)
        else:
            exporter.save_json(sst, args.output)
        
        print(f"Exported to {args.output}")
        return 0
        
    except Exception as e:
        print(f"Error: {e}")
        return 1


def cli_quick(args: argparse.Namespace) -> int:
    """Quick laminate generation."""
    if args.type == "qi":
        laminate = QuickOptimizer.generate_quasi_isotropic(args.plies)
        print(f"Quasi-Isotropic Laminate ({args.plies} plies):")
        print(f"  {laminate.to_notation()}")
    else:
        laminate = QuickOptimizer.optimize_single_laminate(args.plies, generations=50)
        print(f"Optimized Laminate ({args.plies} plies):")
        print(f"  {laminate.to_notation()}")
    
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="composite-sst-optimizer",
        description="Boeing-grade Composite Laminate SST Optimizer"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Optimize command
    opt_parser = subparsers.add_parser("optimize", help="Run SST optimization")
    opt_parser.add_argument(
        "--panels", "-p",
        required=True,
        help="Comma-separated ply counts (e.g., 20,18,16,14,12)"
    )
    opt_parser.add_argument(
        "--generations", "-g",
        type=int,
        default=500,
        help="Maximum generations (default: 500)"
    )
    opt_parser.add_argument(
        "--population", "-n",
        type=int,
        default=100,
        help="Population size (default: 100)"
    )
    opt_parser.add_argument(
        "--mutation-rate", "-m",
        type=float,
        default=0.15,
        help="Mutation rate (default: 0.15)"
    )
    opt_parser.add_argument(
        "--target-fitness", "-t",
        type=float,
        help="Stop when fitness reaches this value"
    )
    opt_parser.add_argument(
        "--output", "-o",
        help="Output file path"
    )
    opt_parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose output"
    )
    
    # Validate command
    val_parser = subparsers.add_parser("validate", help="Validate SST file")
    val_parser.add_argument("input", help="Input JSON file")
    
    # Export command
    exp_parser = subparsers.add_parser("export", help="Convert SST format")
    exp_parser.add_argument("input", help="Input JSON file")
    exp_parser.add_argument("output", help="Output file")
    
    # Quick command
    quick_parser = subparsers.add_parser("quick", help="Quick laminate generation")
    quick_parser.add_argument(
        "--plies", "-n",
        type=int,
        default=16,
        help="Number of plies"
    )
    quick_parser.add_argument(
        "--type", "-t",
        choices=["qi", "optimized"],
        default="qi",
        help="Laminate type"
    )
    
    # Parse args
    args = parser.parse_args(argv)
    
    if args.command == "optimize":
        return cli_optimize(args)
    elif args.command == "validate":
        return cli_validate(args)
    elif args.command == "export":
        return cli_export(args)
    elif args.command == "quick":
        return cli_quick(args)
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())
