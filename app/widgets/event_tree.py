from PySide6.QtWidgets import QTreeView, QVBoxLayout, QWidget, QLineEdit, QHBoxLayout, QPushButton, QLabel, QMenu, QApplication
from PySide6.QtGui import QStandardItemModel, QStandardItem, QAction
from PySide6.QtCore import Qt, QSortFilterProxyModel
from typing import cast
from sqlite3 import Connection

from app.parser.wrapper import CharacterData
from app.data.consts import QT_GREEN, QT_RED, QT_YELLOW
from app.core.app_state import AppStore, AppState, UpdateType, EventBus
from app.util.utils import make_combo_widget
from app.util.animation import flash_item
from .tree_item import RegionItem, EventDisplayItem
from .observer_tab import BaseObserverTab

class EventTreeTab(BaseObserverTab):
    """
    A searchable checklist of event flags, grouped by region.
    Subclasses set TITLE and QUERY, and turn each row of the query into an item in make_item().
    """
    TITLE = ""
    QUERY = ""

    def __init__(self, connection: Connection, store: AppStore, dispatcher: EventBus):
        super().__init__(store)
        self.connection = connection
        self.dispatcher = dispatcher
        self.setWindowTitle(self.TITLE)

        # Create the base model
        self.base_model = QStandardItemModel()

        # Create the filter proxy model
        self.proxy_model = EventFilterProxyModel()
        self.proxy_model.setSourceModel(self.base_model)

        self.tree = QTreeView()
        self.tree.setModel(self.proxy_model)
        self.tree.setUniformRowHeights(True)
        self.tree.setHeaderHidden(True)

        # Set up the top bar
        self.top_bar = QWidget()

        self.button_widget = QWidget()

        self.expand_button = QPushButton("Expand all")
        self.expand_button.pressed.connect(self.tree.expandAll)

        self.collapse_button = QPushButton("Collapse all")
        self.collapse_button.pressed.connect(self.tree.collapseAll)

        self.left_button_layout = QVBoxLayout()
        self.left_button_layout.addWidget(self.expand_button)
        self.left_button_layout.addWidget(self.collapse_button)
        self.button_widget.setLayout(self.left_button_layout)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search...")
        self.search.textChanged.connect(self.update_search_box)

        self.dlc_box = make_combo_widget("DLC", ["Show all", "Don't show", "Only show"], self.proxy_model.set_show_dlc, 0)
        self.show_box = make_combo_widget("Filter selected", ["Show all", "Show checked", "Show unchecked"], self.proxy_model.set_show_checked_only, 0)

        self.top_layout = QHBoxLayout()
        self.top_layout.addWidget(self.button_widget)
        self.top_layout.addWidget(self.search)
        self.top_layout.addWidget(self.dlc_box)
        self.top_layout.addWidget(self.show_box)
        self.top_bar.setLayout(self.top_layout)

        # Bottom text
        self.bottom_text_bar = QLabel("")

        # Layout
        layout = QVBoxLayout(self)
        layout.addWidget(self.top_bar)
        layout.addWidget(self.tree)
        layout.addWidget(self.bottom_text_bar)

        # Populate the model
        self.populate_model()
        self.update_all_region_counts()

        # Context Menu
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.on_context_menu)

        # Resize columns
        self.tree.resizeColumnToContents(0)

    # --- What subclasses provide ---

    def make_item(self, row: tuple) -> tuple[str | None, EventDisplayItem]:
        """Turns a QUERY row into its region name (None for no region) and its tree item."""
        raise NotImplementedError("Subclasses must implement make_item")

    def add_item_actions(self, menu: QMenu, item: EventDisplayItem):
        """Optional: adds extra entries to an item's context menu."""

    # --- Shared logic ---

    def populate_model(self):
        self.event_flag_to_item: dict[int, EventDisplayItem] = {}
        root_item = self.base_model.invisibleRootItem()
        region_items: dict[str, RegionItem] = {}

        rows = self.connection.execute(self.QUERY).fetchall()

        self.base_model.layoutAboutToBeChanged.emit()
        for row in rows:
            region, item = self.make_item(row)
            if region and region not in region_items:
                region_item = RegionItem(self._handle_minor_expansion, self.dispatcher, region)
                root_item.appendRow(region_item)
                region_items[region] = region_item

            parent_item = region_items[region] if region else root_item
            parent_item.appendRow(item)
            self.event_flag_to_item[item.event_id] = item

        self.base_model.layoutChanged.emit()

    def update_all_region_counts(self):
        for i in range(self.base_model.rowCount()):
            region_item = self.base_model.item(i)
            if isinstance(region_item, RegionItem):
                region_item.update_count()

    def sync_ui_data(self, state: AppState):
        """This only runs when visible or upon opening."""
        if state.current_character:
            self.update_with(state.current_character, state)

    def update_with(self, data: CharacterData, state: AppState):
        self.base_model.blockSignals(True)

        is_startup = state.update_type == UpdateType.STARTUP
        self._full_sync(data, is_startup)

        self.base_model.blockSignals(False)
        self.tree.viewport().update()
        self.proxy_model.invalidate()

    def _full_sync(self, data: CharacterData, is_startup: bool):
        root_item = self.base_model.invisibleRootItem()
        for i in range(root_item.rowCount()):
            top_item = root_item.child(i)
            if isinstance(top_item, EventDisplayItem): # Item without a region
                self._sync_item(top_item, data)
            elif isinstance(top_item, RegionItem):
                self._sync_region(top_item, data, is_startup)

    def _sync_region(self, region_item: RegionItem, data: CharacterData, is_startup: bool):
        added = False
        removed = False
        for i in range(region_item.rowCount()):
            item = region_item.child(i)
            if isinstance(item, EventDisplayItem) and self._sync_item(item, data) and item.isEnabled():
                if item.checkState() == Qt.CheckState.Checked: added = True
                else: removed = True
        region_item.update_count()
        # Only flash regions on non-startup major updates if needed
        if not is_startup:
            self._handle_region_flash(region_item, added, removed)

    def _sync_item(self, item: EventDisplayItem, data: CharacterData) -> bool:
        """Updates the item's check mark, returns True if it changed."""
        new_state = Qt.CheckState.Checked if data.get_event_state(item.event_id) else Qt.CheckState.Unchecked
        if item.checkState() == new_state:
            return False
        item.setCheckState(new_state)
        return True

    def _handle_minor_expansion(self, item: QStandardItem):
        """Logic to expand a region if one of its events changes while the folder is closed."""
        region_proxy_index = self.proxy_model.mapFromSource(item.index())
        if self.isVisible() and region_proxy_index.isValid() and not self.tree.isExpanded(region_proxy_index):
            self.tree.expand(region_proxy_index)

    def _handle_region_flash(self, region_item: RegionItem, added: bool, removed: bool):
        """Logic to flash the region item if it is currently collapsed."""
        if not added and not removed:
            return
        region_proxy_index = self.proxy_model.mapFromSource(region_item.index())
        if region_proxy_index.isValid() and not self.tree.isExpanded(region_proxy_index):
            if added and removed: color = QT_YELLOW
            elif added: color = QT_GREEN
            else: color = QT_RED
            flash_item(self.base_model, region_item.index(), color)

    def update_search_box(self, text: str):
        if len(text) > 5:
            self.tree.expandAll()
        self.proxy_model.set_search_text(text)

    def on_context_menu(self, point):
        proxy_index = self.tree.indexAt(point)
        if not proxy_index.isValid():
            return

        source_index = self.proxy_model.mapToSource(proxy_index)
        item = self.base_model.itemFromIndex(source_index)

        menu = QMenu(self)
        if isinstance(item, EventDisplayItem):
            action_copy = QAction("Copy Name", self)
            action_copy.triggered.connect(lambda: QApplication.clipboard().setText(item.text()))
            menu.addAction(action_copy)

            action_copy_id = QAction("Copy Event ID", self)
            action_copy_id.triggered.connect(lambda: QApplication.clipboard().setText(str(item.event_id)))
            menu.addAction(action_copy_id)

            self.add_item_actions(menu, item)

        elif isinstance(item, RegionItem):
            if self.tree.isExpanded(proxy_index):
                action = QAction(f"Collapse {item.region_name}", self)
                action.triggered.connect(lambda: self.tree.collapse(proxy_index))
            else:
                action = QAction(f"Expand {item.region_name}", self)
                action.triggered.connect(lambda: self.tree.expand(proxy_index))
            menu.addAction(action)

        menu.exec(self.tree.viewport().mapToGlobal(point))


class EventFilterProxyModel(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.show_dlc = None
        self.show_checked_only = None
        self.search_text = ""

    def filterAcceptsRow(self, source_row, source_parent):
        model = cast(QStandardItemModel, self.sourceModel())
        index = model.index(source_row, 0, source_parent)
        item = model.itemFromIndex(index)

        if isinstance(item, RegionItem):
            for i in range(item.rowCount()):
                if self.filterAcceptsRow(i, index):
                    return True
            return False
        if not isinstance(item, EventDisplayItem):
            return True #TODO: Maybe?

        if self.show_dlc is not None:
            if self.show_dlc and not item.dlc:
                return False
            elif not self.show_dlc and item.dlc:
                return False

        if self.show_checked_only is not None:
            if self.show_checked_only and item.checkState() != Qt.CheckState.Checked:
                return False
            elif not self.show_checked_only and item.checkState() == Qt.CheckState.Checked:
                return False

        if self.search_text:
            parent_item = item.parent()
            text = self.search_text.lower()
            if parent_item and text in parent_item.text().lower():
                return True
            if text not in item.text().lower():
                return False

        return True

    def set_show_checked_only(self, index: int):
        match index:
            case 0:
                new = None #Show all
            case 1:
                new = 1 #Checked
            case 2:
                new = 0 #Unchecked
            case _:
                raise ValueError(f"Undefined filter index for 'show_checked_only': {index}")
        if self.show_checked_only != new:
            self.show_checked_only = new
            self.invalidateFilter()

    def set_search_text(self, text: str):
        self.search_text = text
        self.invalidateFilter()

    def set_show_dlc(self, index: int):
        match index:
            case 0:
                new = None #Show all
            case 1:
                new = 0 #Don't show
            case 2:
                new = 1 #Only show
            case _:
                raise ValueError(f"Undefined filter index for 'set_show_dlc': {index}")
        if self.show_dlc != new:
            self.show_dlc = new
            self.invalidateFilter()
