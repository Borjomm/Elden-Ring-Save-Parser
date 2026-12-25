from .event_tree import EventTreeTab
from .tree_item import GraceItem

class GraceWindow(EventTreeTab):
    TITLE = "Grace Tracker"
    QUERY = "SELECT event_flag, name, region, is_dlc FROM graces ORDER BY region_order, region, name"

    def make_item(self, row: tuple) -> tuple[str | None, GraceItem]:
        event_id, name, region, dlc = row
        return region, GraceItem(self._handle_minor_expansion, self.dispatcher, name, event_id, dlc)
