from PySide6.QtCore import QTimer

from .app_state import AppStore, UpdateType, DataSource, EventBus, MemoryViewStatus
from app.parser.adapter import ParserAdapter, FileLockedError, ParserError
from app.infrastructure.settings_repository import SettingsRepository
from app.infrastructure.watcher_service import FileWatcherService
from app.infrastructure.event_tracker import EventTracker
from app.parser.live_watcher import LiveWatcherService
from app.parser.state_buffer import DeltaProvider
from app.data.consts import GAME_LOADED_FLAG

RELOAD_MAX_ATTEMPTS = 10
RELOAD_RETRY_MS = 500

class SaveController:
    def __init__(self, store: AppStore, adapter: ParserAdapter, file_watcher: FileWatcherService, live_watcher: LiveWatcherService, settings: SettingsRepository, event_tracker: EventTracker, dispatcher: EventBus):
        self.store = store
        self.adapter = adapter
        self.file_watcher = file_watcher
        self.live_watcher = live_watcher
        self.settings = settings
        self.event_tracker = event_tracker
        self.dispatcher = dispatcher
        self.delta_provider = DeltaProvider(self.adapter)

        # Retries an auto-reload while Elden Ring keeps the save locked
        self._reload_attempts = 0
        self._reload_timer = QTimer()
        self._reload_timer.setSingleShot(True)
        self._reload_timer.setInterval(RELOAD_RETRY_MS)
        self._reload_timer.timeout.connect(self.automatic_parse)
        
        # Connect the watcher to our internal handler
        self.file_watcher.file_changed.connect(self._on_file_modified)

    def toggle_live_mode(self, enabled: bool) -> bool:
        """Action: UI toggles the 'Live Mode' switch."""
        self._cancel_reload()
        self.store.update_state(attach_failed=False)
        if enabled:
            # 1. Stop watching file
            self.file_watcher.stop()
            # 2. Try to attach to Elden Ring memory
            try:
                self.live_watcher.start(self.automatic_parse)
                self.store.update_state(data_source = DataSource.LIVE_MEMORY)
                self.automatic_parse(force_major=True)
                return True
            except ParserError as e:
                self.store.update_state(last_error=str(e), data_source = DataSource.NONE, attach_failed=True, memory_view_status=MemoryViewStatus.NONE)
                return False
        else:
            # 1. Stop memory timer
            self.live_watcher.stop()
            # 2. Resume watching file
            self.load_last_session(startup=False)
            
            return True



    def automatic_parse(self, force_major: bool = False):
        state = self.store.state
        previous = state.current_character
        available_characters = state.available_characters
        try:
            if state.data_source == DataSource.LIVE_MEMORY:
                updated_data = self.live_watcher.check_for_changes()
                memory_status = updated_data.get_event_state(GAME_LOADED_FLAG)
                new_status = MemoryViewStatus.IN_GAME if memory_status else MemoryViewStatus.MENU
                major = force_major or new_status != state.memory_view_status
                if major:
                    print("[MEMORY VIEWER]", "LOADED IN GAME" if memory_status else "LOADED IN MENU")
            elif state.data_source == DataSource.SAVE_FILE and state.current_path and state.current_slot is not None:
                updated_data = self.adapter.load_character_save(state.current_path, state.current_slot)
                available_characters = updated_data.get_characters()
                self._reload_attempts = 0
                major = force_major
                new_status = MemoryViewStatus.MENU
            else:
                return
            if major or previous is None:
                self.store.update_state(
                    previous_character=None,
                    current_character=updated_data,
                    available_characters=available_characters,
                    memory_view_status = new_status,
                    update_type=UpdateType.MAJOR
                )
            else:
                event_deltas = self.delta_provider.get_event_deltas(previous, updated_data)
                item_deltas = self.delta_provider.get_item_deltas(previous, updated_data)
                changed = bool(event_deltas or item_deltas)
                if changed:
                    self.dispatcher.dispatch_event_deltas(event_deltas, item_deltas)
                    if self.settings.get_event_logging():
                        logged_deltas = event_deltas
                        if self.settings.get_skip_reset_flags():
                            logged_deltas = [delta for delta in event_deltas if not self.event_tracker.is_reset_flag(delta.event_id)]
                        if logged_deltas:
                            self.event_tracker.display_deltas(logged_deltas)
                    if item_deltas and self.settings.get_item_logging():
                        self.event_tracker.display_item_changes(item_deltas)
                
                self.store.update_state(
                    previous_character=previous,
                    current_character=updated_data,
                    available_characters=available_characters,
                    update_type=UpdateType.MINOR if changed else UpdateType.NONE
                )
                
            self.store.update_state(update_type=UpdateType.NONE, last_error = None)
        except ParserError as e:
            if state.data_source == DataSource.SAVE_FILE:
                self._handle_reload_error(e)
                return
            self.live_watcher.stop()
            self.store.update_state(
                last_error=str(e), update_type = UpdateType.NONE, data_source = DataSource.NONE, attach_failed=True, memory_view_status=MemoryViewStatus.NONE
            )



    def open_new_file(self, filepath: str, slot: int = 0, startup: bool = False):
        """Action: User manually selects a new .sl2 file."""
        self._cancel_reload()
        self.store.update_state(last_error=None)
        
        try:
            # 1. Load the headers (Character slots)
            headers = self.adapter.load_headers_save(filepath)
            
            # 2. Filter out empty slots (optional, or keep all 10)
            # available = [h for h in headers if h.name]
            
            # 3. Update state with the new file info
            self.store.update_state(
                current_path=filepath,
                available_characters=headers,
                current_slot=None,
                current_character=None,
                recent_files=self.settings.get_recent_list(),
                update_type = UpdateType.NONE
            )
            
            # 4. Update the OS watcher to point to the new file
            
            # 5. Persist the path to settings
            self.settings.save_session(filepath, 0)
            self.select_character_slot(slot, startup)

            self.file_watcher.set_path(filepath)

        except ParserError as e:

            self.store.update_state(last_error=str(e), update_type = UpdateType.NONE, data_source = DataSource.NONE)

    def select_character_slot(self, index: int, startup: bool = False):
        """Action: User clicks a character in the dropdown."""
        self._cancel_reload()
        path = self.store.state.current_path
        if not path:
            return
        
        try:
            data = self.adapter.load_character_save(path, index)
            
            self.store.update_state(
                current_slot=index,
                previous_character=None,
                current_character=data,
                update_type = UpdateType.STARTUP if startup else UpdateType.MAJOR,
                data_source = DataSource.SAVE_FILE,
                memory_view_status = MemoryViewStatus.NONE,
                attach_failed = False,
                last_error = None
            )
            
            # Persist choice
            self.settings.save_session(path, index)

            self.store.update_state(update_type = UpdateType.NONE)

        except ParserError as e:
            self.store.update_state(last_error=str(e), update_type = UpdateType.NONE, data_source = DataSource.NONE)

    def _on_file_modified(self):
        """Trigger: The FileWatcher detected a change on disk."""
        # Only reload if we actually have a slot selected
        state = self.store.state
        if state.current_slot is None:
            return

        print(f"Auto-reload triggered for: {state.current_path}")
        self._cancel_reload()
        QTimer.singleShot(0, self.automatic_parse)
        

    def _cancel_reload(self):
        self._reload_timer.stop()
        self._reload_attempts = 0

    def _handle_reload_error(self, error: ParserError):
        """Internal: Elden Ring often locks the file while writing, so try again later."""
        self._reload_attempts += 1
        if isinstance(error, FileLockedError) and self._reload_attempts < RELOAD_MAX_ATTEMPTS:
            self._reload_timer.start()
            return
        # Keep the watcher and the loaded character, so the next save reloads normally
        self._reload_attempts = 0
        self.store.update_state(last_error=f"Auto-reload failed: {error}", update_type=UpdateType.NONE)


    def load_last_session(self, startup: bool = True):
        """Action: Called on App Startup to restore previous state."""
        last_path = self.settings.get_last_path()
        last_slot = self.settings.get_last_slot()
        
        if last_path:
            self.open_new_file(last_path, last_slot if last_slot is not None else 0, startup = startup)

    def open_recent(self, filepath: str, slot: int):
        self.open_new_file(filepath, slot)
        

    def get_last_known_dir(self):
        return self.settings.get_last_path()
