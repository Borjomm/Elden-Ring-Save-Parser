"""Build a separate Events dictionary from a Map for Goblins export."""

import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from app.data.consts import REGION_MAP


ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("disable", "disable2", "enable", "enable2")
ENCOUNTERS = {366: "Boss", 367: "Enemy", 369: "Hostile NPC", 371: "Scarab"}
SPECIAL = {365: "Grace", 368: "Grace", 370: "Imp Statue", 374: "Spiritspring",
           375: "Summoning Pool", 376: "Material Node", 80: "Merchant", 87: "Region"}
LOCATIONS = {name.removesuffix(": Overworld") for name in REGION_MAP.values()} | {
    "Carian Study Hall", "Carian Study Hall (Inverted)", "Elphael, Brace of the Haligtree",
    "Ainsel River Main", "Nokron, Eternal City", "Nokstella, Eternal City",
    "Fringefolk Hero's Grave", "Leyndell Catacombs", "The Shaded Castle",
    "Leyndell, Royal/Ashen Capital", "Brace of the Haligtree",
}


def area_name(point):
    area, x, z = (int(point[key]) for key in ("areaNo", "gridXNo", "gridZNo"))
    key = area * 100 + x
    if area in (60, 61):
        key = key * 100 + z
    return REGION_MAP.get(key, f"Map {key}").removesuffix(": Overworld")


def describe(point, event_id, texts):
    """Keep location and encounter context even when a reward has its own ID."""
    icon = int(point["iconId"])
    lines = point["text"]
    first, last = lines[0], lines[-1]["text"]
    location = area_name(point)
    if len(lines) > 1 and (last in LOCATIONS or last in location):
        location = last
    elif len(location) > 85:
        # A map tile can span several regions. Keep the region names in the UI.
        location = " / ".join(dict.fromkeys(part.split(" - ")[0] for part in location.split("; ")))
    labels = list(dict.fromkeys(text.removeprefix("- ") for text in texts if text != location))
    if not labels and len(lines) > 1:
        # A location caption can have a different flag from the actual pickup.
        return None
    if icon in ENCOUNTERS:
        category = ENCOUNTERS[icon]
        if int(first.get("disable", 0)) != event_id:
            category = "Item"
            labels.insert(0, first["text"])
    elif 349 <= icon <= 364 or icon in (372, 373):
        category = "Gesture" if 60800 <= event_id <= 60899 else "Item"
    else:
        category = SPECIAL.get(icon, "NPC" if icon < 100 else "Unknown")
        if category == "NPC" and not first.get("disable"):
            location = first["text"]
        if icon == 375:
            labels = ["Summoning Pool", *labels]
        if icon == 374 and labels == ["Sealed"]:
            labels = ["Spiritspring Seal"]
    return category, location, " — ".join(labels)


def collect(points, known):
    """Group locally first, then merge shared IDs across distinct map points."""
    sources = defaultdict(list)
    definitions = defaultdict(list)
    for point_id, point in points.items():
        groups = defaultdict(list)
        for line in point["text"]:
            for field in FIELDS:
                flag = int(line.get(field, 0))
                if not flag or known.get(flag) == "Mod":
                    continue
                sources[flag].append((point_id, point["iconId"], field, line["text"]))
                if field == "disable" and flag not in known:
                    groups[flag].append(line["text"])
        for flag, texts in groups.items():
            entry = describe(point, flag, texts)
            if entry:
                definitions[flag].append(entry)

    rows = {}
    for flag, entries in sorted(definitions.items()):
        categories = {category for category, _, _ in entries}
        places = defaultdict(dict)
        for _, location, label in entries:
            places[label][location] = None
        descriptions = []
        for label, locations in places.items():
            if len(locations) > 3:
                descriptions.append(f"{label} ({len(entries)} map points)")
            else:
                area = " / ".join(locations)
                descriptions.append(f"{area} | {label}" if label else area)
        tags = "MFG, Unverified" + (", Shared" if len(entries) > 1 else "")
        category = entries[0][0] if len(categories) == 1 else "Unknown"
        rows[flag] = (" / ".join(descriptions), category, tags)
    return rows, sources


def write_preview(folder, rows, sources, known):
    # Never reopen a preview that may now contain hand-edited definitions.
    folder.mkdir(parents=True, exist_ok=False)
    with closing(sqlite3.connect(folder / "goblins.db")) as db, db:
        db.execute("""CREATE TABLE event_dictionary (
            event_id INTEGER PRIMARY KEY, description TEXT NOT NULL,
            category TEXT, tags TEXT, event_name TEXT UNIQUE
        )""")
        db.executemany("INSERT INTO event_dictionary VALUES (?, ?, ?, ?, NULL)",
                       ((flag, *row) for flag, row in rows.items()))
    with (folder / "review.csv").open("x", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["event_id", "status", "category", "description", "tags",
                         "point_ids", "icons", "fields", "source_lines"])
        for flag, refs in sorted(sources.items()):
            status = "existing" if flag in known else "preview" if flag in rows else "review"
            desc, category, tags = rows.get(flag, ("", known.get(flag, ""), ""))
            columns = ["; ".join(dict.fromkeys(str(ref[i]) for ref in refs)) for i in range(3)]
            writer.writerow([flag, status, category, desc, tags, *columns,
                             json.dumps(refs, ensure_ascii=False)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT.parent / "item flags/worldmappoints.json")
    parser.add_argument("--output", type=Path, help="New directory for the preview DB and CSV. Omit for dry run.")
    args = parser.parse_args()
    uri = (ROOT / "app/gamedata.db").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        known = dict(db.execute("SELECT event_id, category FROM event_dictionary"))
    points = json.loads(args.source.read_text(encoding="utf-8-sig"))
    rows, sources = collect(points, known)
    print(f"{len(points)} points, {len(rows)} candidates, "
          f"{len(sources.keys() & known.keys())} existing, "
          f"{len(sources.keys() - rows.keys() - known.keys())} for review")
    print(Counter(category for _, category, _ in rows.values()))
    if args.output:
        if args.output.exists():
            parser.error("Choose a new output directory to preserve previous research.")
        write_preview(args.output, rows, sources, known)


if __name__ == "__main__":
    main()
