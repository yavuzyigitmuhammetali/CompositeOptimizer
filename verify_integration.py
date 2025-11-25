"""
Verification Script for Audit System Integration
=================================================

This script verifies that the audit system integration is complete and syntactically correct.

Run this before starting the full application to catch any integration errors.
"""

import sys


def verify_imports():
    """Verify all required imports are available."""
    print("=" * 60)
    print("STEP 1: Verifying Imports...")
    print("=" * 60)

    errors = []

    # Test audit_engine import
    try:
        import audit_engine
        print("✓ audit_engine imported successfully")
    except ImportError as e:
        errors.append(f"✗ Failed to import audit_engine: {e}")

    # Test audit_window import
    try:
        from ui.audit_window import AuditReportDialog
        print("✓ ui.audit_window.AuditReportDialog imported successfully")
    except ImportError as e:
        errors.append(f"✗ Failed to import AuditReportDialog: {e}")

    # Test main_window import (this will fail if syntax errors exist)
    try:
        from ui.main_window import MainWindow
        print("✓ ui.main_window.MainWindow imported successfully")
    except Exception as e:
        errors.append(f"✗ Failed to import MainWindow: {e}")

    return errors


def verify_main_window_methods():
    """Verify that MainWindow has the required audit methods."""
    print("\n" + "=" * 60)
    print("STEP 2: Verifying MainWindow Methods...")
    print("=" * 60)

    errors = []

    try:
        from ui.main_window import MainWindow

        # Check for _prepare_data_for_audit method
        if hasattr(MainWindow, '_prepare_data_for_audit'):
            print("✓ MainWindow._prepare_data_for_audit() exists")
        else:
            errors.append("✗ MainWindow._prepare_data_for_audit() not found")

        # Check for _on_run_audit_clicked method
        if hasattr(MainWindow, '_on_run_audit_clicked'):
            print("✓ MainWindow._on_run_audit_clicked() exists")
        else:
            errors.append("✗ MainWindow._on_run_audit_clicked() not found")

    except Exception as e:
        errors.append(f"✗ Could not verify methods: {e}")

    return errors


def verify_audit_engine():
    """Verify audit engine functionality."""
    print("\n" + "=" * 60)
    print("STEP 3: Verifying Audit Engine Functionality...")
    print("=" * 60)

    errors = []

    try:
        import numpy as np
        import audit_engine

        # Create a simple test grid
        test_grid = np.array([
            [2, 2],
            [3, 3],
            [0, 0],
            [1, 1],
            [1, 1],
            [0, 0],
            [3, 3],
            [2, 2],
        ], dtype=np.int8)

        # Run audit
        results = audit_engine.run_full_audit(test_grid)

        # Verify results structure
        if 'results' in results and 'summary' in results and 'passed' in results:
            print("✓ Audit engine returned valid results structure")
            print(f"  - Total rules validated: {len(results['results'])}")
            print(f"  - Average score: {results['summary']['average_score']:.2f}/100")
        else:
            errors.append("✗ Audit engine results missing required keys")

    except Exception as e:
        errors.append(f"✗ Audit engine test failed: {e}")

    return errors


def main():
    """Main verification routine."""
    print("\n")
    print("╔" + "═" * 58 + "╗")
    print("║" + " " * 10 + "AUDIT SYSTEM INTEGRATION VERIFICATION" + " " * 10 + "║")
    print("╚" + "═" * 58 + "╝")
    print()

    all_errors = []

    # Run verification steps
    all_errors.extend(verify_imports())
    all_errors.extend(verify_main_window_methods())
    all_errors.extend(verify_audit_engine())

    # Print summary
    print("\n" + "=" * 60)
    print("VERIFICATION SUMMARY")
    print("=" * 60)

    if not all_errors:
        print("\n✅ ALL CHECKS PASSED!")
        print("\nThe audit system integration is complete and ready to use.")
        print("\nNext steps:")
        print("  1. Run: python main.py")
        print("  2. Configure and run an optimization")
        print("  3. Click '🛡️ RUN CERTIFICATION AUDIT'")
        print("  4. View the audit report dialog")
        print()
        return 0
    else:
        print("\n❌ ERRORS FOUND:")
        for error in all_errors:
            print(f"  {error}")
        print("\nPlease fix the errors above before running the application.")
        print()
        return 1


if __name__ == "__main__":
    sys.exit(main())
