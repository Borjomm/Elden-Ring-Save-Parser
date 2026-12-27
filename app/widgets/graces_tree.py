from app.parser.wrapper import CharacterData
from .event_tree import EventTreeTab
from .tree_item import GraceItem

ERDTREE_ON_FIRE = 118
ROYAL_CAPITAL_GRACES = (71100, 71101, 71102, 71103, 71104, 71105, 71107, 71108, 71109)


class GraceWindow(EventTreeTab):
    TITLE = "Grace Tracker"
    QUERY = "SELECT event_flag, name, region, is_dlc FROM graces ORDER BY region_order, region, name"

    def _full_sync(self, data: CharacterData, is_startup: bool):
        # The same region also contains the sewers and Fractured Marika.
        available = not data.get_event_state(ERDTREE_ON_FIRE)
        for flag in ROYAL_CAPITAL_GRACES:
            item = self.event_flag_to_item.get(flag)
            if item is not None:
                item.setEnabled(available)
        super()._full_sync(data, is_startup)

    def make_item(self, row: tuple) -> tuple[str | None, GraceItem]:
        event_id, name, region, dlc = row
        return region, GraceItem(self._handle_minor_expansion, self.dispatcher, name, event_id, dlc)
