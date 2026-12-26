import sqlite3
from contextlib import closing, nullcontext
from pathlib import Path

from app.data.consts import TEMP_DB_PATH
from app.data.containers import EventFlag, ResearchPreferences


def read_flags(conn: sqlite3.Connection) -> dict[int, EventFlag]:
    rows = conn.execute("SELECT event_id, description, category, tags, event_name FROM event_dictionary")
    return {key: EventFlag(key, desc, category or "", tags or "", event_name=name)
            for key, desc, category, tags, name in rows}


def check_names(flags: dict[int, EventFlag]):
    owners = {}
    for flag in flags.values():
        name = flag.event_name
        if name is not None:
            if name in owners:
                raise ValueError(f'The name "{name}" conflicts between events {owners[name]} and {flag.event_id}.')
            owners[name] = flag.event_id


class EventDefinitions:
    def __init__(self, main: sqlite3.Connection):
        self.main = main
        filename = main.execute("PRAGMA database_list").fetchone()[2]
        self.main_path = Path(filename).resolve() if filename else None
        self.path: Path | None = None
        self.flags = read_flags(main)
        self.available = True

    def _open(self, path: Path, create: bool = False):
        for reserved in (self.main_path, Path(TEMP_DB_PATH).resolve()):
            if reserved and (path == reserved or
                             (path.exists() and reserved.exists() and path.samefile(reserved))):
                raise ValueError("Choose a separate file outside the main and history databases.")
        mode = "rwc" if create else "rw"
        return closing(sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True, timeout=1))

    def select(self, prefs: ResearchPreferences, *, create: bool = False):
        flags = read_flags(self.main)
        path = None
        if prefs.separate_definitions:
            if not prefs.definitions_path.strip():
                raise ValueError("Choose a separate database file.")
            path = Path(prefs.definitions_path).resolve()
            with self._open(path, create) as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                if create and not conn.execute("SELECT 1 FROM sqlite_schema").fetchone():
                    conn.execute("""
                        CREATE TABLE event_dictionary (
                            event_id INTEGER PRIMARY KEY UNIQUE,
                            description TEXT NOT NULL, category TEXT, tags TEXT,
                            event_name TEXT UNIQUE
                        )
                    """)
                columns = {row[1]: row for row in conn.execute("PRAGMA table_info(event_dictionary)")}
                if (set(columns) != {"event_id", "description", "category", "tags", "event_name"}
                        or columns["event_id"][5] != 1 or columns["event_id"][2].upper() != "INTEGER"):
                    raise ValueError("This file does not have a compatible event_dictionary table.")
                flags.update(read_flags(conn))
                check_names(flags)
        # Activate only after the candidate dictionary has passed validation.
        self.path = path
        self.flags = flags
        self.available = True

    def submit(self, flag: EventFlag):
        if not self.available:
            raise ValueError("Select an available database in Preferences before submitting.")
        target = self._open(self.path) if self.path else nullcontext(self.main)
        with target as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            flags = read_flags(self.main)
            if self.path:
                flags.update(read_flags(conn))
            flags[flag.event_id] = flag
            check_names(flags)
            conn.execute("""
                INSERT INTO event_dictionary (event_id, description, category, tags, event_name)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    description = excluded.description, category = excluded.category,
                    tags = excluded.tags, event_name = excluded.event_name
            """, (flag.event_id, flag.description, flag.category, flag.tags, flag.event_name))
        self.flags = flags
