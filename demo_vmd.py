
"""
Visual Matrix Designer - Interactive Demo

This demo shows how to use the Visual Matrix Designer (VMD) module
for defining composite layup blueprints with an Excel-like interface.

Usage:
    python demo_vmd.py

Author: Boeing Composite Optimizer Team
"""

import sys
from PySide6.QtWidgets import QApplication

from core.matrix_model import MatrixBlueprint, LOCKED_0, LOCKED_90, FREE
from ui.matrix_editor import MatrixEditorDialog


def demo_programmatic_usage():
    """
    Demonstrate programmatic usage of MatrixBlueprint.

    This shows how to create and manipulate blueprints in code
    (e.g., for automated testing or batch processing).
    """
    print("=" * 70)
    print("PROGRAMMATIC USAGE DEMO")
    print("=" * 70)

    # Create a blueprint
    blueprint = MatrixBlueprint(max_plies=50, num_panels=20)

    print(f"\n1. Created blueprint: {blueprint}")

    # Set some locked cells
    blueprint.grid[0:5, 0:10] = LOCKED_0   # Top 5 plies, first 10 panels: 0°
    blueprint.grid[10:15, 5:15] = LOCKED_90  # Middle section: 90°

    print("\n2. Applied some locked orientations")

    # Get statistics
    stats = blueprint.get_statistics()
    print(f"\n3. Statistics:")
    print(f"   - Total cells: {stats['total_cells']}")
    print(f"   - Locked cells: {stats['locked_cells']} ({stats['percent_locked']:.1f}%)")
    print(f"   - Free cells: {stats['free_cells']}")
    print(f"   - Orientations:")
    for angle, count in stats['orientation_counts'].items():
        if count > 0:
            print(f"     * {angle}: {count} plies")

    # Validate
    is_valid, error = blueprint.validate()
    print(f"\n4. Validation: {'✓ PASSED' if is_valid else f'✖ FAILED ({error})'}")

    # Create a copy
    blueprint_copy = blueprint.copy()
    print(f"\n5. Created independent copy: {blueprint_copy}")

    # Reset original
    blueprint.reset()
    print(f"\n6. Reset original blueprint (copy remains unchanged)")
    print(f"   - Original locked cells: {blueprint.get_statistics()['locked_cells']}")
    print(f"   - Copy locked cells: {blueprint_copy.get_statistics()['locked_cells']}")

    print("\n" + "=" * 70)
    print("PROGRAMMATIC DEMO COMPLETE")
    print("=" * 70 + "\n")


def demo_interactive_gui():
    """
    Launch the interactive GUI demo.

    This shows the full Visual Matrix Designer dialog with:
    - Paint tools for each orientation
    - Real-time visual feedback
    - Statistics display
    - Validation
    """
    print("=" * 70)
    print("INTERACTIVE GUI DEMO")
    print("=" * 70)
    print("\nLaunching Visual Matrix Designer...")
    print("\nINSTRUCTIONS:")
    print("  1. Select a paint tool from the toolbar (0°, 90°, +45°, -45°, Free, Empty)")
    print("  2. Click and drag on the grid to paint cells")
    print("  3. Watch the statistics update in real-time")
    print("  4. Click 'Validate Blueprint' to check integrity")
    print("  5. Click 'Reset All' to clear the grid")
    print("  6. Close the dialog to return to this script")
    print("\n" + "=" * 70 + "\n")

    # Create Qt application
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)

    # Create a sample blueprint (50 plies x 20 panels)
    blueprint = MatrixBlueprint(max_plies=50, num_panels=20)

    # Pre-populate with some example data
    blueprint.grid[0, :] = LOCKED_0      # First ply: all 0°
    blueprint.grid[-1, :] = LOCKED_0     # Last ply: all 0°
    blueprint.grid[24:26, :] = LOCKED_90  # Middle plies: 90°

    # Launch the editor dialog
    dialog = MatrixEditorDialog(blueprint)
    dialog.exec()

    # Show final statistics
    print("\n" + "=" * 70)
    print("FINAL BLUEPRINT STATISTICS")
    print("=" * 70)
    stats = blueprint.get_statistics()
    print(f"Total cells: {stats['total_cells']}")
    print(f"Locked cells: {stats['locked_cells']} ({stats['percent_locked']:.1f}%)")
    print(f"Free cells: {stats['free_cells']}")
    print(f"Empty cells: {stats['empty_cells']}")
    print("\nOrientation distribution:")
    for angle, count in stats['orientation_counts'].items():
        print(f"  {angle}: {count} plies")
    print("=" * 70 + "\n")


def demo_performance_test():
    """
    Demonstrate performance with large grids.

    Tests the maximum expected grid size (200 plies x 100 panels = 20,000 cells).
    """
    import time

    print("=" * 70)
    print("PERFORMANCE TEST - LARGE GRID (200x100 = 20,000 cells)")
    print("=" * 70)

    # Test initialization
    print("\n1. Testing initialization...")
    start = time.time()
    blueprint = MatrixBlueprint(200, 100)
    elapsed = (time.time() - start) * 1000
    print(f"   ✓ Created 200x100 grid in {elapsed:.2f}ms")
    print(f"   ✓ Memory usage: {blueprint.grid.nbytes / 1024:.1f} KB")

    # Test bulk operations
    print("\n2. Testing bulk operations...")
    start = time.time()
    blueprint.grid[0:50, :] = LOCKED_0
    blueprint.grid[50:100, :] = LOCKED_90
    elapsed = (time.time() - start) * 1000
    print(f"   ✓ Set 10,000 cells in {elapsed:.2f}ms")

    # Test statistics (Numba-accelerated)
    print("\n3. Testing statistics calculation...")
    start = time.time()
    stats = blueprint.get_statistics()
    elapsed = (time.time() - start) * 1000
    print(f"   ✓ Computed statistics in {elapsed:.2f}ms")
    print(f"   ✓ Locked cells: {stats['locked_cells']:,}")

    # Test validation
    print("\n4. Testing validation...")
    start = time.time()
    is_valid, _ = blueprint.validate()
    elapsed = (time.time() - start) * 1000
    print(f"   ✓ Validated 20,000 cells in {elapsed:.2f}ms")

    # Estimate FPS capability
    frame_time_ms = elapsed  # Validation is the bottleneck
    fps = 1000 / frame_time_ms if frame_time_ms > 0 else float('inf')
    print(f"\n5. Performance summary:")
    print(f"   ✓ Estimated FPS capability: {fps:.0f} FPS")
    print(f"   ✓ Target: 60 FPS (16.67ms frame budget)")
    print(f"   ✓ Status: {'✓ PASSED' if fps >= 60 else '✖ NEEDS OPTIMIZATION'}")

    print("\n" + "=" * 70 + "\n")


def main():
    """Main demo entry point."""
    print("\n" + "=" * 70)
    print("VISUAL MATRIX DESIGNER (VMD) - COMPREHENSIVE DEMO")
    print("Boeing Composite Optimizer - High-Performance Layup Blueprint Editor")
    print("=" * 70 + "\n")

    # Run demos
    demo_programmatic_usage()
    demo_performance_test()

    # Ask user if they want to launch GUI
    print("\nWould you like to launch the interactive GUI demo?")
    print("(Press Enter to launch, or Ctrl+C to exit)")

    try:
        input()
        demo_interactive_gui()
    except KeyboardInterrupt:
        print("\n\nDemo cancelled by user.")

    print("\nDemo complete! 🚀\n")


if __name__ == '__main__':
    main()
