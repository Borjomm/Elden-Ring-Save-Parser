import csv
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from tools.import_goblins import collect, write_preview


def point(icon, *lines):
    return {
        "iconId": str(icon), "areaNo": "10", "gridXNo": "0", "gridZNo": "0",
        "text": [{"text": name, "enable": "10007001",
                  **({"disable": str(flag)} if flag else {})} for name, flag in lines],
    }


class GoblinsImportTests(unittest.TestCase):
    def test_group_by_flag_including_repeated_secondary_ids(self):
        points = {"1": point(354, ("Bottle", 1), ("Hat", 2), ("Gloves", 2), ("Hat", 2))}
        rows, _ = collect(points, {})
        self.assertEqual(rows[1][0], "Stormveil Castle | Bottle")
        self.assertEqual(rows[2][0], "Stormveil Castle | Hat — Gloves")

    def test_keep_boss_context_without_overwriting_known_boss(self):
        points = {"1": point(366, ("Margit", 1), ("- Talisman Pouch", 2), ("Stormveil Castle", 1))}
        rows, _ = collect(points, {1: "Boss"})
        self.assertEqual(set(rows), {2})
        self.assertEqual(rows[2][:2], ("Stormveil Castle | Margit — Talisman Pouch", "Item"))

    def test_unflagged_first_line_and_secondary_conditions(self):
        entry = point(17, ("Tower", None), ("NPC", 2), ("Ignore", 10007001))
        entry["text"][1].update(enable2="3", disable2="4")
        rows, refs = collect({"1": entry}, {10007001: "Mod"})
        self.assertEqual(set(refs), {2, 3, 4})
        self.assertEqual(set(rows), {2})
        self.assertEqual(rows[2][0], "Tower | NPC")

    def test_location_only_flag_stays_in_review(self):
        points = {"1": point(359, ("Erdtree Heal", 1), ("Leyndell, Royal/Ashen Capital", 2))}
        rows, refs = collect(points, {})
        self.assertIn(2, refs)
        self.assertNotIn(2, rows)

    def test_shared_id_and_non_destructive_preview(self):
        points = {"1": point(367, ("Jar", 10007082), ("- Shard", 10007082)),
                  "2": point(367, ("Jar", 10007082), ("- Shard", 10007082))}
        known = {10007001: "Mod"}
        rows, refs = collect(points, known)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "preview"
            write_preview(target, rows, refs, known)
            with self.assertRaises(FileExistsError):
                write_preview(target, rows, refs, known)
            with closing(sqlite3.connect(target / "goblins.db")) as db:
                self.assertEqual(db.execute("SELECT * FROM event_dictionary").fetchall(), [
                    (10007082, "Stormveil Castle | Jar — Shard", "Enemy", "MFG, Unverified, Shared", None)
                ])
            with (target / "review.csv").open(encoding="utf-8-sig", newline="") as file:
                self.assertEqual(next(csv.DictReader(file))["point_ids"], "1; 2")
