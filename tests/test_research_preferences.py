import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

from app.data.containers import EventDelta, EventFlag, ResearchPreferences
from app.infrastructure.event_tracker import EventTracker
from app.infrastructure.settings_repository import SettingsRepository
from app.main_window import MainWindow
from app.util.db import load_event_names
from app.widgets.event_editor import EventEditor
from app.widgets.research_preferences import PreferencesDialog


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.main = sqlite3.connect(self.root / "main.db")
        self.addCleanup(self.main.close)
        self.main.executescript("""
            CREATE TABLE event_dictionary (event_id INTEGER PRIMARY KEY,
                description TEXT NOT NULL, category TEXT, tags TEXT, event_name TEXT UNIQUE);
            INSERT INTO event_dictionary VALUES (1, 'Original', '', '', 'original'),
                                                (2, 'Fallback', '', '', 'fallback');
        """)
        self.tracker = EventTracker(self.main)
        self.repo = self.tracker.definitions
        self.settings = SettingsRepository()
        self.settings.settings = QSettings(str(self.root / "test.ini"), QSettings.Format.IniFormat)
        self.controller = SimpleNamespace(event_tracker=self.tracker, settings=self.settings)
        self.event_editor_tab = EventEditor(self.controller)
        self.addCleanup(self.event_editor_tab.close)
        self.path = self.root / "research #1.db"
        self.custom = ResearchPreferences(separate_definitions=True, definitions_path=str(self.path))
        self.override = EventFlag(1, "Override", "", "", event_name="custom")

    def apply(self, prefs):
        MainWindow._apply_preferences(self, prefs)

    def test_modes_and_visible_history(self):
        self.tracker.display_deltas([EventDelta(1, True)])
        item = self.event_editor_tab.model.item(0).child(0)
        self.apply(self.custom)
        self.assertTrue(self.event_editor_tab.submit_item(self.override))
        self.assertIn("Override", item.text())
        self.assertEqual(item.data(Qt.ItemDataRole.UserRole).display_val, 1)
        self.assertEqual(self.repo.flags[2].description, "Fallback")
        self.assertEqual(load_event_names(self.main), {"original": 1, "fallback": 2})
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(load_event_names(conn), {"custom": 1})
        self.apply(ResearchPreferences())
        self.assertIn("Original", item.text())
        self.repo.submit(replace(self.override, event_name="main_edit"))
        self.assertEqual(load_event_names(self.main)["main_edit"], 1)
        self.apply(self.custom)
        self.assertEqual(self.repo.flags[1].event_name, "custom")

    def test_reject_conflicts_and_missing_destination(self):
        self.apply(self.custom)
        with self.assertRaises(ValueError):
            self.repo.submit(replace(self.override, event_name="fallback"))
        self.path.unlink()
        with self.assertRaises(sqlite3.Error):
            self.repo.submit(self.override)
        self.assertFalse(self.path.exists())
        self.assertIn("original", load_event_names(self.main))

    def test_invalid_destinations_leave_active_mode_intact(self):
        self.apply(self.custom)
        other = self.root / "unrelated.db"
        with closing(sqlite3.connect(other)) as conn:
            conn.execute("CREATE TABLE unrelated (id INTEGER)")
        for path in (other, self.root / "main.db", self.root, ""):
            with self.assertRaises((ValueError, sqlite3.Error)):
                self.apply(replace(self.custom, definitions_path=str(path)))
            self.assertEqual(self.repo.path, self.path)
            self.assertEqual(self.settings.get_research_preferences(), self.custom)
        with closing(sqlite3.connect(other)) as conn:
            self.assertEqual(conn.execute("SELECT name FROM sqlite_schema").fetchall(), [("unrelated",)])

    def test_switch_preserves_unsubmitted_edit(self):
        detail = self.event_editor_tab.detail_view
        detail.load(self.repo.flags[1])
        detail.description.insert(" draft")
        with self.assertRaises(ValueError):
            self.apply(self.custom)
        self.assertFalse(self.path.exists())
        self.assertEqual(detail.description.text(), "Original draft")
        detail.unload()
        self.apply(self.custom)
        self.assertEqual(self.repo.path, self.path)

    def test_configured_missing_file_is_not_recreated_on_startup(self):
        with self.assertRaises(sqlite3.Error):
            self.repo.select(self.custom)
        self.assertFalse(self.path.exists())
        self.repo.available = False
        with self.assertRaises(ValueError):
            self.repo.submit(self.override)
        self.assertIn("original", load_event_names(self.main))

    def test_draft_cancel_and_apply(self):
        self.settings.set_event_logging(True)
        self.settings.set_item_logging(True)
        self.settings.set_skip_reset_flags(True)
        prefs = self.settings.get_research_preferences()
        self.assertEqual(prefs, ResearchPreferences(True, True, True))
        dialog = PreferencesDialog(None, prefs, self.apply)
        dialog.separate.setChecked(True)
        dialog.path.setText(str(self.path))
        dialog.reject()
        self.assertFalse(self.path.exists())
        self.assertEqual(self.settings.get_research_preferences(), prefs)
        dialog.events.setChecked(False)
        self.assertFalse(dialog.skip.isEnabled())
        self.assertTrue(dialog.items.isEnabled())
        self.assertTrue(dialog.apply())
        self.assertTrue(self.path.exists())
        dialog.main.setChecked(True)
        dialog.reject()
        self.assertEqual(self.settings.get_research_preferences(),
                         replace(self.custom, skip_reset_flags=True, item_logging=True,
                                 screenshot_folder=dialog.folder.text()))

    @patch("app.infrastructure.event_tracker.make_small_screenshot_and_save")
    def test_screenshot_per_batch_and_text_only_preview(self, capture):
        from PySide6.QtGui import QPixmap

        def save_image(path):
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.white)
            return pixmap.save(path, "JPG")

        capture.side_effect = save_image
        self.apply(ResearchPreferences(event_logging=True, capture_screenshots=True,
                                       screenshot_folder=str(self.root)))
        self.tracker.display_deltas([EventDelta(1, True), EventDelta(2, False)])
        capture.assert_called_once()
        batch = self.tracker.pending[0]
        self.assertEqual(Path(batch.screenshot_path).parent, self.root)
        detail = self.event_editor_tab.detail_view
        detail.load(batch.flags[0], batch.screenshot_path)
        self.assertFalse(detail.image_label.pixmap().isNull())
        detail.load(batch.flags[1])
        detail.image_label.update_pixmap()
        self.assertEqual(detail.image_label.text(), "No Image Loaded")

    @patch("app.infrastructure.event_tracker.make_small_screenshot_and_save")
    def test_history_and_capture_failure(self, capture):
        history = self.root / "history.db"
        with patch("app.infrastructure.event_tracker.TEMP_DB_PATH", str(history)):
            self.tracker.display_deltas([EventDelta(1, True)])
            capture.assert_not_called()
            self.apply(replace(self.custom, event_logging=True, capture_screenshots=True,
                               screenshot_folder=str(self.root)))
            self.event_editor_tab.submit_item(self.override)
            self.tracker.display_deltas([])
            capture.assert_not_called()
            capture.return_value = False
            self.tracker.display_deltas([EventDelta(1, False), EventDelta(2, True)])
            capture.assert_called_once()
            self.tracker.save_history()
            self.tracker.save_history()
            self.event_editor_tab.clear_data()
            self.assertTrue(self.path.exists())
        with closing(sqlite3.connect(history)) as conn:
            self.assertEqual(conn.execute("SELECT image_link FROM screenshots").fetchall(), [("",), ("",)])
            self.assertEqual(conn.execute("SELECT description FROM events ORDER BY log_id").fetchall(),
                             [("Original",), ("Override",), ("Fallback",)])
