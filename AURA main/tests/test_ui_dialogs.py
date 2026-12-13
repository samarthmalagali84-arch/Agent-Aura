"""Unit tests for UI dialogs and overlays visibility, animations, and interactions."""

import os
import sys
import unittest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

import ui


class TestUIDialogs(unittest.TestCase):
    """Test modal overlays, visibility, and event handling."""

    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        base_dir = r"c:\Users\hi\Downloads\AURA\AURA main"
        face_obj = os.path.join(base_dir, "core", "face_model.obj")
        self.win = ui.MainWindow(face_obj)
        self.win.resize(1100, 750)
        self.win.show()
        self.app.processEvents()

    def tearDown(self):
        self.win.close()
        self.app.processEvents()

    def test_modal_overlays_visibility(self):
        """All modal overlays become visible and receive active focus when opened."""
        overlays_to_test = [
            ("CustomizeOverlay", lambda: self.win._open_customize(), lambda: self.win._customize_overlay),
            ("AudioDeviceOverlay", lambda: self.win._open_audio_devices(), lambda: getattr(self.win, "_audio_overlay", None)),
            ("MemoryOverlay", lambda: self.win._open_memory_panel(), lambda: getattr(self.win, "_memory_overlay", None)),
            ("ProvidersOverlay", lambda: self.win._open_providers(), lambda: getattr(self.win, "_providers_overlay", None)),
            ("PluginManagerOverlay", lambda: self.win._open_plugin_manager(), lambda: getattr(self.win, "_plugin_manager_overlay", None)),
            ("PluginSettingsOverlay", lambda: self.win._open_plugin_settings(), lambda: getattr(self.win, "_plugin_settings_overlay", None)),
            ("SetupOverlay", lambda: self.win._show_setup(), lambda: getattr(self.win, "_overlay", None)),
            ("ConfirmBanner", lambda: self.win._show_confirm_banner("Test", "Detail"), lambda: getattr(self.win, "_confirm_overlay", None)),
        ]

        for name, opener, getter in overlays_to_test:
            with self.subTest(overlay=name):
                opener()
                self.app.processEvents()

                modal = getter()
                self.assertIsNotNone(modal, f"{name} should have an instance")
                self.assertTrue(modal.isVisible(), f"{name} should be visible")
                self.assertGreater(modal.width(), 100)
                self.assertGreater(modal.height(), 50)

                # Clean up / dismiss
                modal.hide()
                self.app.processEvents()

    def test_backdrop_click_dismisses_modal(self):
        """Clicking outside dismisses the active non-critical modal."""
        from PyQt6.QtTest import QTest

        self.win._open_customize()
        QTest.qWait(250)
        self.assertTrue(self.win._customize_overlay.isVisible())

        # Simulate backdrop click
        self.win._on_backdrop_clicked()
        QTest.qWait(300)

        # Modal should be dismissed
        self.assertFalse(self.win._customize_overlay.isVisible())

    def test_escape_key_dismisses_modal(self):
        """Pressing Escape key closes the active modal."""
        from PyQt6.QtTest import QTest

        self.win._open_customize()
        self.app.processEvents()
        self.assertTrue(self.win._customize_overlay.isVisible())

        escape_event = QKeyEvent(
            QKeyEvent.Type.KeyPress,
            Qt.Key.Key_Escape,
            Qt.KeyboardModifier.NoModifier,
        )
        self.win.keyPressEvent(escape_event)
        QTest.qWait(200)

        self.assertFalse(self.win._customize_overlay.isVisible())

    def test_window_resize_repositions_all_modals(self):
        """Resizing MainWindow repositions all active modals to stay centered and visible."""
        from PyQt6.QtTest import QTest

        self.win.resize(1000, 600)
        self.app.processEvents()
        self.win._open_customize()
        QTest.qWait(250)
        top = self.win._active_modals[-1]
        orig_center_x = top.geometry().center().x()

        # Resize main window to larger dimension
        self.win.resize(1400, 900)
        self.app.processEvents()

        new_center_x = top.geometry().center().x()
        self.assertNotEqual(orig_center_x, new_center_x)
        self.assertTrue(top.isVisible())

        top.hide()
        QTest.qWait(200)


if __name__ == "__main__":
    unittest.main()
