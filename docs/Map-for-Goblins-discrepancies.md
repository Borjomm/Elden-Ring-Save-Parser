# Map for Goblins checklist discrepancies

Compared `../item flags/worldmappoints.json` with the `bosses` and `graces` tables in
`app/gamedata.db` at commit `c8cec25`. The JSON is a local export outside the repository.

| Checklist | Rows | Exact ID in `disable` | Marker with different ID | No matching marker found |
|---|---:|---:|---:|---:|
| Bosses | 207 | 203 | 3 | 1 |
| Graces | 419 | 408 | 9 | 2 |
| Total | 626 | 611 | 12 | 3 |

For each unmatched ID, I checked `enable`, `disable`, `enable2`, and `disable2` and compared
labels and locations. A marker can disappear for several reasons, so its `disable` value
alone does not establish a boss defeat, reward pickup, or grace activation.

## Bosses

| Boss | Checklist flag | Map point | Mod `disable` | Evidence |
|---|---:|---:|---:|---|
| Ancient Dragon Lansseax | 1041520800 | 696 | 530300 | The boss and Lansseax's Glaive share this flag. |
| Fire Giant | 1252520800 | 745 | 1052520800 | Grace marker 303 also uses the mod's boss flag as `enable`. |
| Dryleaf Dane | 2049440800 | — | — | No matching boss marker found. |
| Jagged Peak Drake | 2052400700 | 51037 | 2052400800 | The other drake at point 51027 matches 2049410800. |

Keep the checklist IDs pending verification. Compare both flags before and after each
fight, then reload the save to check which changes persist. For Lansseax, also record
when the reward enters the inventory.

## Leyndell, Royal Capital

Map points 11–19 all use `disable = 118`. The local event dictionary labels this flag
“Story: Erdtree on Fire”. The checklist uses it for availability and still reads each
grace's own flag for completion.

| Map point | Grace | Checklist flag |
|---:|---|---:|
| 11 | Elden Throne | 71100 |
| 12 | Erdtree Sanctuary | 71101 |
| 13 | East Capital Rampart | 71102 |
| 14 | Lower Capital Church | 71103 |
| 15 | Avenue Balcony | 71104 |
| 16 | West Capital Rampart | 71105 |
| 17 | Queen's Bedchamber | 71107 |
| 18 | Fortified Manor, First Floor | 71108 |
| 19 | Divine Bridge | 71109 |

While `118` is active, the nine entries appear in gray and retain their checkmarks.
Only Fractured Marika and the five Subterranean Shunning-Grounds graces count toward
regional progress. Ashen Capital flags `71120`–`71125` remain independent. Loading a
character with `118` clear restores normal styling and counts all 15 entries again.

The exact timing of `118` relative to the capital's transformation still needs an
in-game check. Compare saves before and after the Forge and Maliketh.

## Graces without a matching marker

| Grace | Checklist flag | Evidence |
|---|---:|---|
| Table of Lost Grace / Roundtable Hold | 71190 | No matching grace label or ID found. |
| Stone Platform – Fractured Marika | 71900 | Point 764 mentions Stone Platform under the final boss flag 19000800. |
