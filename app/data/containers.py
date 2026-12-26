from dataclasses import dataclass, replace
import os

@dataclass(frozen=True)
class ResearchPreferences:
    event_logging: bool = False
    skip_reset_flags: bool = False
    item_logging: bool = False
    capture_screenshots: bool = False
    screenshot_folder: str = "tmp/screenshots"
    separate_definitions: bool = False
    definitions_path: str = ""


@dataclass(frozen=True)
class WikiSettingsContainer:
    root_path: str
    parse_path: str
    db_path: str

@dataclass(frozen=True)
class EventFlag:
    event_id: int
    description: str
    category: str
    tags: str
    screenshot_id: int = -1
    display_val: int = -1
    event_name: str | None = None # Used on wiki pages: event:some_name

    def __str__(self):
        if self.display_val == 1:
            switch = " (OFF -> ON)"
        elif self.display_val == 0:
            switch = " (ON -> OFF)"
        else:
            switch = ""
        name = f" ({self.event_name})" if self.event_name else ""
        return f"ID {self.event_id}{name} [{self.category} flag] - {self.description}{switch}"
    
    def add_temp_info(self, screenshot_id: int, display_val: int):
        return replace(self, screenshot_id=screenshot_id, display_val=display_val)

@dataclass(frozen=True)
class DisplayedDeltaChange:
    timestamp: int
    screenshot_path: str
    flags: list[EventFlag]

    def __iter__(self):
        for flag in self.flags:
            yield flag

    def __str__(self):
        s = f"{self.timestamp}: EventDelta Change with {len(self.flags)} flag toggles\n"
        if self.screenshot_path:
            s += f"Screenshot: {os.path.abspath(self.screenshot_path)}\n"
        s += '\n'.join(f"\t{str(flag)}" for flag in self.flags)
        return s
    
    def __len__(self):
        return len(self.flags)

@dataclass(frozen=True)
class EventDelta:
    event_id: int
    val: bool

@dataclass(frozen=True)
class HasItemDelta:
    item_id: int
    val: bool

    def __str__(self):
        return ("GOT " if self.val else "LOST ") + hex(self.item_id)
    
    def __repr__(self):
        return ("GOT " if self.val else "LOST ") + hex(self.item_id)