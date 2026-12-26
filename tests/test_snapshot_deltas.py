import ctypes
import sys
import unittest
from unittest.mock import Mock, patch

from app.core.app_state import AppStore, DataSource
from app.core.save_controller import SaveController
from app.data.block import PYTHON_BLOCK_MAP
from app.data.consts import GAME_LOADED_FLAG
from app.data.containers import EventDelta, HasItemDelta
from app.parser.adapter import ParserAdapter, ParserError
from app.parser.models import CCharacterData
from app.parser.state_buffer import DeltaProvider
from app.parser.wrapper import CharacterData


def snapshot(*events, items=()):
    data = CCharacterData()
    for event_id in events:
        block, remainder = divmod(event_id, 1000)
        byte, bit = divmod(PYTHON_BLOCK_MAP[block] + remainder, 8)
        data.eventFlags[byte] |= 1 << (7 - bit)
    data.allItemsCount = len(items)
    data.allItems[:len(items)] = items
    return CharacterData(data)


class SnapshotTests(unittest.TestCase):
    def test_partial_live_read_does_not_inherit_file_data(self):
        save, live = Mock(), Mock()
        live.init.return_value = 0

        def read_save(pointer, path, slot, headers_only):
            data = ctypes.cast(pointer, ctypes.POINTER(CCharacterData)).contents
            data.characterSelection[slot].level = 25
            data.player.level = 25
            data.allItemsCount = 1
            data.allItems[0] = 123
            return int(headers_only)

        save.update_character_data.side_effect = read_save
        live.parse_character_data.return_value = True
        with patch("app.parser.adapter.ctypes.CDLL", side_effect=[save, live]):
            adapter = ParserAdapter()
        original = adapter.load_character_save("test.sl2", 3)
        current = adapter.parse_character_data_live()
        adapter.load_headers_save("other.sl2")
        self.assertEqual(original.player.level, 25)
        self.assertTrue(original.has_item(123))
        self.assertEqual(current.player.level, 0)
        self.assertEqual(current.get_character_info(3).level, 0)
        self.assertFalse(current.has_item(123))
        adapter.close_live()

    def test_item_comparisons_are_directional_and_repeatable(self):
        a = snapshot(items=(100, 100, 200, 0, 0xFFFFFFFF))
        b = snapshot(items=(200, 300))
        diff = DeltaProvider.get_item_deltas
        self.assertEqual(diff(a, b), [HasItemDelta(300, True), HasItemDelta(100, False)])
        self.assertEqual(diff(b, a), [HasItemDelta(100, True), HasItemDelta(300, False)])
        self.assertEqual(diff(a, a), [])
        self.assertEqual(a.item_ids, frozenset({100, 200}))

    @unittest.skipUnless(sys.platform == "win32", "Uses the Windows comparison DLL")
    def test_native_comparison_uses_only_the_supplied_pair(self):
        provider = DeltaProvider(ParserAdapter())
        a = snapshot(76101)
        b = snapshot(76101, 10000800)
        other = snapshot(3180)
        self.assertEqual(provider.get_event_deltas(a, b), [EventDelta(10000800, True)])
        self.assertEqual(provider.get_event_deltas(other, other), [])
        self.assertEqual(provider.get_event_deltas(b, a), [EventDelta(10000800, False)])
        self.assertEqual(provider.get_event_deltas(a, b), [EventDelta(10000800, True)])


class ControllerSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.store = AppStore()
        self.adapter = Mock()
        self.live = Mock()
        self.tracker = Mock()
        self.dispatcher = Mock()
        settings = Mock()
        settings.get_event_logging.return_value = True
        settings.get_item_logging.return_value = True
        settings.get_skip_reset_flags.return_value = True
        self.controller = SaveController(
            self.store, self.adapter, Mock(), self.live, settings, self.tracker, self.dispatcher
        )
        self.provider = Mock()
        self.controller.delta_provider = self.provider

    def test_unrelated_read_and_failed_reload_do_not_change_baseline(self):
        a = snapshot()
        b = snapshot(10002200, 10000800, items=(101,))
        self.store.update_state(
            data_source=DataSource.SAVE_FILE, current_path="a.sl2", current_slot=0,
            current_character=a,
        )
        self.adapter.load_character_save.side_effect = [snapshot(3), ParserError("busy"), b]
        self.adapter.load_character_save("other.sl2", 1)
        self.controller.automatic_parse()
        self.assertIs(self.store.state.current_character, a)
        self.provider.get_event_deltas.assert_not_called()

        events = [EventDelta(10002200, True), EventDelta(10000800, True)]
        items = [HasItemDelta(101, True)]
        self.provider.get_event_deltas.return_value = events
        self.provider.get_item_deltas.return_value = items
        self.tracker.is_reset_flag.side_effect = lambda flag: flag == 10002200
        self.controller.automatic_parse()
        self.provider.get_event_deltas.assert_called_once_with(a, b)
        self.provider.get_item_deltas.assert_called_once_with(a, b)
        self.dispatcher.dispatch_event_deltas.assert_called_once_with(events, items)
        self.tracker.display_deltas.assert_called_once_with(events[1:])
        self.tracker.display_item_changes.assert_called_once_with(items)
        self.assertIs(self.store.state.previous_character, a)
        self.assertIs(self.store.state.current_character, b)

    def test_disabled_or_fully_filtered_logging_still_dispatches(self):
        self.store.update_state(data_source=DataSource.SAVE_FILE, current_path="a.sl2",
                                current_slot=0, current_character=snapshot())
        events = [EventDelta(10002200, True)]
        items = [HasItemDelta(101, True)]
        self.provider.get_event_deltas.return_value = events
        self.provider.get_item_deltas.return_value = items
        self.tracker.is_reset_flag.return_value = True
        for enabled in (False, True):
            self.controller.settings.get_event_logging.return_value = enabled
            self.adapter.load_character_save.return_value = snapshot(10002200, items=(101,))
            self.controller.automatic_parse()
            self.dispatcher.dispatch_event_deltas.assert_called_once_with(events, items)
            self.tracker.display_deltas.assert_not_called()
            self.tracker.display_item_changes.assert_called_once_with(items)
            self.dispatcher.reset_mock()
            self.tracker.reset_mock()

    def test_first_read_and_menu_transitions_establish_new_baselines(self):
        self.store.update_state(data_source=DataSource.LIVE_MEMORY)
        first = snapshot(GAME_LOADED_FLAG)
        second = snapshot(GAME_LOADED_FLAG, 3180)
        self.live.check_for_changes.side_effect = [first, snapshot(), second]
        for _ in range(3):
            self.controller.automatic_parse()
        self.assertIs(self.store.state.current_character, second)
        self.assertIsNone(self.store.state.previous_character)
        self.assertEqual(self.provider.method_calls, [])
        self.dispatcher.dispatch_event_deltas.assert_not_called()
        self.tracker.display_deltas.assert_not_called()
        self.tracker.display_item_changes.assert_not_called()
