"""
Phase 3 Integration Test - Quick Verification
==============================================

This script tests that the Anytime worker can be instantiated and
integrates correctly with the GUI architecture.

Run this before launching the full GUI to catch integration errors early.
"""

import sys
import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

from core.rules import RuleConfig
from ui.worker_anytime import AnytimeOptimizationWorker


def test_worker_instantiation():
    """Test 1: Worker can be created without errors."""
    print("\n" + "=" * 60)
    print("TEST 1: Worker Instantiation")
    print("=" * 60)

    try:
        target_counts = {0: 10, 90: 10, 45: 10, -45: 10}
        config = RuleConfig(
            symmetry_enforced=True,
            max_contiguity=3,
            damtol_rule=True,
            disorientation_rule=True
        )

        worker = AnytimeOptimizationWorker(
            target_counts=target_counts,
            rule_config=config,
            num_panels=5,
            pop_size=50
        )

        print("✓ Worker created successfully")
        print(f"  - Target counts: {target_counts}")
        print(f"  - Num panels: {worker.num_panels}")
        print(f"  - Pop size: {worker.pop_size}")
        print()

        return True

    except Exception as e:
        print(f"✗ FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_worker_signals():
    """Test 2: Worker has all required signals."""
    print("=" * 60)
    print("TEST 2: Signal Verification")
    print("=" * 60)

    try:
        worker = AnytimeOptimizationWorker(
            target_counts={0: 10, 90: 10, 45: 10, -45: 10},
            rule_config=RuleConfig(),
            num_panels=5
        )

        required_signals = [
            'progress_updated',
            'solution_found',
            'log_message',
            'error_occurred',
            'optimization_complete'
        ]

        all_ok = True
        for sig_name in required_signals:
            if hasattr(worker, sig_name):
                print(f"  ✓ {sig_name}")
            else:
                print(f"  ✗ {sig_name} MISSING")
                all_ok = False

        print()
        return all_ok

    except Exception as e:
        print(f"✗ FAILED: {str(e)}")
        return False


def test_short_optimization():
    """Test 3: Run optimization for 2 seconds and stop."""
    print("=" * 60)
    print("TEST 3: Short Optimization Run (2 seconds)")
    print("=" * 60)

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)

    try:
        target_counts = {0: 10, 90: 10, 45: 10, -45: 10}
        config = RuleConfig(
            symmetry_enforced=True,
            max_contiguity=3,
            damtol_rule=True
        )

        worker = AnytimeOptimizationWorker(
            target_counts=target_counts,
            rule_config=config,
            num_panels=5,
            pop_size=50,
            stagnation_threshold=20
        )

        # Tracking
        progress_count = 0
        solution_count = 0
        log_count = 0

        def on_progress(gen, fit, stag):
            nonlocal progress_count
            progress_count += 1
            if progress_count % 50 == 0:
                print(f"  Progress: Gen {gen}, Fitness {fit:.6f}, Stagnation {stag}")

        def on_solution(sst):
            nonlocal solution_count
            solution_count += 1
            print(f"  ✓ New solution found! (Total: {solution_count})")

        def on_log(msg):
            nonlocal log_count
            log_count += 1

        def on_complete(sst):
            print(f"\n✓ Optimization complete!")
            print(f"  - Progress updates: {progress_count}")
            print(f"  - Solutions found: {solution_count}")
            print(f"  - Log messages: {log_count}")
            print(f"  - Final SST: {sst is not None}")

        def on_error(msg):
            print(f"✗ ERROR: {msg}")

        # Connect signals
        worker.progress_updated.connect(on_progress)
        worker.solution_found.connect(on_solution)
        worker.log_message.connect(on_log)
        worker.optimization_complete.connect(on_complete)
        worker.error_occurred.connect(on_error)

        # Start worker
        print("Starting worker...")
        worker.start()

        # Stop after 2 seconds
        def stop_worker():
            print("\nStopping worker...")
            worker.stop()

            # Wait for thread to finish
            worker.wait(5000)  # 5 second timeout

            print("\n" + "=" * 60)
            print("TEST 3 COMPLETE")
            print("=" * 60)

            # Exit app
            QTimer.singleShot(100, app.quit)

        QTimer.singleShot(2000, stop_worker)

        # Run event loop
        app.exec()

        return True

    except Exception as e:
        print(f"✗ FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 10 + "PHASE 3 INTEGRATION TEST SUITE" + " " * 18 + "║")
    print("╚" + "=" * 58 + "╝")

    results = []

    # Test 1
    results.append(("Worker Instantiation", test_worker_instantiation()))

    # Test 2
    results.append(("Signal Verification", test_worker_signals()))

    # Test 3
    results.append(("Short Optimization", test_short_optimization()))

    # Summary
    print("\n")
    print("=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    all_passed = True
    for name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"  {name}: {status}")
        if not passed:
            all_passed = False

    print("=" * 60)

    if all_passed:
        print("\n✓ ALL TESTS PASSED")
        print("Phase 3 integration is working correctly!")
        print("\nYou can now run the GUI: python main_gui.py")
    else:
        print("\n✗ SOME TESTS FAILED")
        print("Please review the errors above before running the GUI.")

    print()


if __name__ == "__main__":
    main()
