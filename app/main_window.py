from PySide6.QtWidgets import QMainWindow, QTabWidget, QVBoxLayout, QWidget, QStatusBar, QMenuBar
from sqlite3 import Connection, Error
from app.widgets.research_preferences import PreferencesDialog
from app.data.containers import ResearchPreferences
from functools import partial

from app.widgets.file_io_widget import FileIOWidget
from app.widgets.boss_tree import BossWindow
from app.widgets.graces_tree import GraceWindow
from app.widgets.wiki_tree import WikiWindow
from app.widgets.event_editor import EventEditor
from app.util import utils
from app.core.app_state import AppStore, AppState, EventBus, DataSource
from app.core.save_controller import SaveController

class MainWindow(QMainWindow):
    def __init__(self, store: AppStore, controller: SaveController, db_conn: Connection, dispatcher: EventBus):
        super().__init__()
        self.store = store
        self.controller = controller
        self.db_conn = db_conn # Passed to Checklist tabs later
        self.dispatcher = dispatcher
        self._last_recent_list = self.controller.settings.get_recent_list()
        
        self.setWindowTitle("Elden Ring Save Inspector")
        self.setGeometry(*utils.get_spawn_coordinates())

        # 1. Main Layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # 1.5 Menu

        # 2. File Selection Area (Top)
        # We pass the controller so it can trigger "Open File"
        self.file_header = FileIOWidget(self, self.controller, self.store, self.toggle_live_mode)
        layout.addWidget(self.file_header)

        # 3. Content Tabs
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.boss_tab = BossWindow(self.db_conn, self.store, self.dispatcher)
        self.tabs.addTab(self.boss_tab, "Bosses")
        self.grace_tab = GraceWindow(self.db_conn, self.store, self.dispatcher)
        self.tabs.addTab(self.grace_tab, "Graces")
        self.wiki_tab = WikiWindow(self.db_conn, self.store, self.dispatcher)
        self.tabs.addTab(self.wiki_tab, "Wiki")
        self.event_editor_tab = EventEditor(self.controller)
        self.tabs.addTab(self.event_editor_tab, "Events")

        self._make_menu()
        tracker = controller.event_tracker
        tracker.preferences = controller.settings.get_research_preferences()
        if tracker.preferences.separate_definitions:
            try:
                tracker.definitions.select(tracker.preferences)
            except (OSError, Error, ValueError) as exc:
                tracker.definitions.available = False
                utils.display_alert(f"Separate database unavailable: {exc}\n"
                                    "Showing main definitions. Submit is disabled until you apply Preferences.")
            self.event_editor_tab.refresh_definitions()

        # 4. Status Bar (To show errors or loading states)
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # 5. Connect to the Store to react to changes
        self.store.state_changed.connect(self.on_state_changed)

    def toggle_live_mode(self, enabled: bool):
        self.controller.toggle_live_mode(enabled)

    def on_state_changed(self, state: AppState):
        """The UI 'paints' itself based on the current AppState."""
        
        # Update File Widget
        self.file_header.update_from_state(state)

        # File controls only work outside of live mode
        file_mode = state.data_source != DataSource.LIVE_MEMORY
        self.file_header.toggle(file_mode)
        self.load_recent.setEnabled(file_mode)

        if state.recent_files != self._last_recent_list:
            self._last_recent_list = state.recent_files
            self._regenerate_recent_menu()
        
        # Update Status Bar
        if state.attach_failed:
            err_msg = state.last_error
            self.file_header.live_checkbox.setChecked(False)
            if err_msg:
                self.status_bar.showMessage(err_msg)
        elif state.last_error:
            self.status_bar.showMessage(f"Error: {state.last_error}")
        elif state.data_source == DataSource.LIVE_MEMORY:
            self.status_bar.showMessage("Watching: Elden Ring memory")
        elif state.current_path and state.data_source == DataSource.SAVE_FILE:
            self.status_bar.showMessage(f"Watching: {state.current_path}")
        else:   
            self.status_bar.showMessage("Ready. Please select a save file.")

    def _preferences(self):
        dialog = PreferencesDialog(self, self.controller.event_tracker.preferences, self._apply_preferences)
        dialog.exec()
        dialog.deleteLater()

    def _apply_preferences(self, prefs: ResearchPreferences):
        tracker = self.controller.event_tracker
        previous = tracker.preferences
        changed = (prefs.separate_definitions != previous.separate_definitions or
                   prefs.separate_definitions and prefs.definitions_path != previous.definitions_path)
        refresh = changed or not tracker.definitions.available
        if refresh and self.event_editor_tab.detail_view.has_edits():
            raise ValueError("Submit or clear the pending definition in Events before switching databases.")
        if refresh or prefs.separate_definitions:
            tracker.definitions.select(prefs, create=changed)
            self.event_editor_tab.refresh_definitions(clear_editor=refresh)
        tracker.preferences = prefs
        self.controller.settings.set_research_preferences(prefs)

    def _save_history(self):
        try:
            self.controller.event_tracker.save_history()
        except (Error, OSError) as exc:
            utils.display_alert(f"Could not save event history: {exc}")

    def _make_menu(self):
 
        self.menu = QMenuBar()
        self.file_menu = self.menu.addMenu("File")
        self.load_recent = self.file_menu.addMenu("Load Recent")
        self._regenerate_recent_menu()
        exit_action = utils.make_action(self, "Exit", self.close, "Ctrl+Q")
        self.file_menu.addAction(exit_action)

        self.tool_menu = self.menu.addMenu("Tools")
        self.tool_menu.addAction(utils.make_action(self, "Preferences\u2026", self._preferences))
        self.tool_menu.addSeparator()
        self.tool_menu.addAction(utils.make_action(self, "Print all items", self._print_all_items, "Ctrl+P"))
        self.tool_menu.addAction(utils.make_action(self, "Save logged events to database", self._save_history))
        self.tool_menu.addAction(utils.make_action(self, "Clear event session", self.event_editor_tab.clear_data))

        self.setMenuBar(self.menu)

    def _print_all_items(self):
        char = self.store.state.current_character
        if char is not None:
            self.controller.event_tracker.print_all_items(char, self.store.state.data_source == DataSource.SAVE_FILE)

    def _regenerate_recent_menu(self):
        self.load_recent.clear()
        if not self._last_recent_list:
            self.load_recent.addAction("No recent files").setEnabled(False)
            return
        
        for p, s in self._last_recent_list:
            action = utils.make_action(self, p, partial(self.controller.open_recent, p, s))
            self.load_recent.addAction(action)


