"""
Quick test to verify MainWindow VMD integration works correctly.
"""

import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow

def test_main_window_initialization():
    """Test that MainWindow initializes with VMD components."""
    print("Testing MainWindow initialization with VMD integration...")

    # Create application
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)

    # Create main window
    window = MainWindow()

    # Verify VMD components exist
    assert hasattr(window, 'radio_advanced'), "Missing radio_advanced"
    assert hasattr(window, 'advanced_settings_widget'), "Missing advanced_settings_widget"
    assert hasattr(window, 'btn_open_matrix_designer'), "Missing btn_open_matrix_designer"
    assert hasattr(window, 'lbl_matrix_status'), "Missing lbl_matrix_status"
    assert hasattr(window, 'matrix_blueprint'), "Missing matrix_blueprint"

    # Verify spinboxes for master laminate
    assert hasattr(window, 'spin_0'), "Missing spin_0"
    assert hasattr(window, 'spin_90'), "Missing spin_90"
    assert hasattr(window, 'spin_45'), "Missing spin_45"
    assert hasattr(window, 'spin_m45'), "Missing spin_m45"

    # Verify initial state
    assert window.matrix_blueprint is None, "Blueprint should be None initially"
    assert not window.radio_advanced.isChecked(), "Advanced mode should not be checked initially"
    assert window.radio_auto.isChecked(), "Auto mode should be checked initially"

    print("✓ All VMD components initialized correctly")
    print(f"✓ Master laminate spinboxes: 0°={window.spin_0.value()}, 90°={window.spin_90.value()}, ±45°={window.spin_45.value()}/{window.spin_m45.value()}")

    # Test mode switching (functional test)
    print("\nTesting mode switching...")
    print(f"  Initial state: auto={window.radio_auto.isChecked()}, manual={window.radio_manual.isChecked()}, advanced={window.radio_advanced.isChecked()}")

    # Test auto mode
    window.radio_auto.setChecked(True)
    window._on_mode_changed()
    assert window.radio_auto.isChecked() and not window.radio_manual.isChecked() and not window.radio_advanced.isChecked()
    assert window.master_group.isEnabled(), "Master group should be enabled in auto mode"
    print("  ✓ Auto mode state correct")

    # Test manual mode
    window.radio_manual.setChecked(True)
    window._on_mode_changed()
    assert not window.radio_auto.isChecked() and window.radio_manual.isChecked() and not window.radio_advanced.isChecked()
    assert not window.master_group.isEnabled(), "Master group should be disabled in manual mode"
    print("  ✓ Manual mode state correct")

    # Test advanced mode
    window.radio_advanced.setChecked(True)
    window._on_mode_changed()
    assert not window.radio_auto.isChecked() and not window.radio_manual.isChecked() and window.radio_advanced.isChecked()
    assert not window.master_group.isEnabled(), "Master group should be disabled in advanced mode"
    print("  ✓ Advanced mode state correct")

    print("✓ Mode switching logic works correctly (Note: Widget visibility requires full UI initialization)")

    return True

if __name__ == '__main__':
    try:
        success = test_main_window_initialization()
        if success:
            print("\n" + "="*60)
            print("✓ ALL TESTS PASSED - MainWindow VMD Integration Working!")
            print("="*60)
            sys.exit(0)
    except Exception as e:
        print(f"\n✖ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
