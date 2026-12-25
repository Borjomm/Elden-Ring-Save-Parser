from PySide6.QtWidgets import QMenu
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtCore import QUrl

from .event_tree import EventTreeTab
from .tree_item import BossItem, EventDisplayItem

class BossWindow(EventTreeTab):
    TITLE = "Boss Tracker"
    QUERY = "SELECT event_flag, name, region, is_remembrance, is_dlc, link FROM bosses ORDER BY is_dlc, region, name"

    def make_item(self, row: tuple) -> tuple[str | None, BossItem]:
        event_id, name, region, remembrance, dlc, link = row
        return region, BossItem(self._handle_minor_expansion, self.dispatcher, name, event_id, remembrance, dlc, link)

    def add_item_actions(self, menu: QMenu, item: EventDisplayItem):
        if isinstance(item, BossItem) and item.link:
            action_wiki = QAction(f"Open Wiki: {item.text()}", self)
            action_wiki.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(item.link)))
            menu.addAction(action_wiki)
