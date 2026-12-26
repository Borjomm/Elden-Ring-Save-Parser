from app.data.consts import MAX_DELTAS
from app.data.containers import EventDelta, HasItemDelta
from app.parser.adapter import ParserAdapter
from app.parser.models import CEventDelta
from app.parser.wrapper import CharacterData


class DeltaProvider:
    """Compare any two snapshots, independently of the order they were read."""

    def __init__(self, lib: ParserAdapter):
        self.lib = lib

    def get_event_deltas(self, previous: CharacterData, current: CharacterData) -> list[EventDelta]:
        output = (CEventDelta * MAX_DELTAS)()
        count = self.lib.parse_deltas(previous, current, output)
        return [EventDelta(output[i].event_id, output[i].changed_to) for i in range(count)]

    @staticmethod
    def get_item_deltas(previous: CharacterData, current: CharacterData) -> list[HasItemDelta]:
        added = current.item_ids - previous.item_ids
        removed = previous.item_ids - current.item_ids
        return [HasItemDelta(i, True) for i in added] + [HasItemDelta(i, False) for i in removed]
