import sqlite3
import unittest
from unittest.mock import Mock

from PySide6.QtWidgets import QApplication

from app.core.app_state import AppStore, EventBus, UpdateType
from app.widgets.graces_tree import GraceWindow


class GraceVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        conn = sqlite3.connect("file:app/gamedata.db?mode=ro", uri=True)
        self.addCleanup(conn.close)
        self.store = AppStore()
        self.tab = GraceWindow(conn, self.store, EventBus())
        self.addCleanup(self.tab.close)
        self.tab.show()
        self.items = self.tab.event_flag_to_item
        self.region = self.items[71100].parent()

    def load(self, update_type, *flags):
        character = Mock()
        character.get_event_state.side_effect = set(flags).__contains__
        self.store.update_state(current_character=character, update_type=update_type)

    def visible(self):
        proxy = self.tab.proxy_model
        return {key for key, item in self.items.items() if proxy.mapFromSource(item.index()).isValid()}

    def test_transition_and_earlier_save(self):
        self.load(UpdateType.STARTUP, 71100, 73500)
        before = self.visible()
        self.assertTrue(self.region.text().endswith("(2/15)"))
        self.load(UpdateType.MINOR, 118, 71100, 73500)
        self.assertEqual(self.visible(), before)
        self.assertEqual({key for key, item in self.items.items() if not item.isEnabled()},
                         {71100, 71101, 71102, 71103, 71104, 71105, 71107, 71108, 71109})
        self.assertTrue(self.region.text().endswith("(1/6)"))
        self.assertTrue({71900, 73500, 71120}.issubset(self.visible()))
        self.load(UpdateType.MAJOR, 71100, 73500)
        self.assertEqual(self.visible(), before)
        self.assertTrue(all(item.isEnabled() for item in self.items.values()))
        self.assertTrue(self.region.text().endswith("(2/15)"))

    def test_hidden_tab_and_filters(self):
        self.tab.hide()
        self.load(UpdateType.STARTUP, 118, 71100, 71120)
        self.tab.show()
        self.tab.search.setText("Elden Throne")
        self.tab.proxy_model.set_show_checked_only(1)
        self.assertEqual(self.visible(), {71100, 71120})
        self.assertFalse(self.items[71100].isEnabled())
        self.assertTrue(self.items[71120].isEnabled())
