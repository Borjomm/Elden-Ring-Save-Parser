# Map for Goblins — 77 flags for review

These IDs were held out of the first Goblins preview. Each row describes a map label and the conditions attached to it. Verify the gameplay trigger before assigning an event name. Point IDs refer to entries in `worldmappoints.json`.

[CSV with only the 77 pending flags](Map-for-Goblins-review.csv) · [Examples from the preview](#examples-from-the-preview)

## Where to start

- **Great Runes** — Compare flags `171` and `191` after defeating Godrick and again after visiting the Divine Tower. The map uses both on the same label.
- **Shared condition** — Flag `400209` appears on both the Heartbroken Maiden and Miriel. Check the two locations independently.
- **Leyndell** — Point `18201` assigns `11057000` to the location caption. The Erdtree Heal line uses `11007991`. Track both before attributing the pickup.

## Primary enable (39)

Each flag below appears in the `enable` field. Other conditions come from the same text lines.

| Flag | Label | Location or map area | Point | Icon | Other conditions |
|---:|---|---|---|---|---|
| `171` | Godrick's Great Rune | Divine Tower of Limgrave | 6650 | 364 | enable2 10007034 / disable 191 |
| `172` | Radahn's Great Rune | Divine Tower of Caelid | 6652 | 364 | enable2 10007034 / disable 192 |
| `173` | Morgott's Great Rune | Divine Tower of East Altus | 6653 | 364 | enable2 10007034 / disable 193 |
| `174` | Rykard's Great Rune | Divine Tower of West Altus | 6651 | 364 | enable2 10007034 / disable 194 |
| `175` | Mohg's Great Rune | Divine Tower of East Altus | 6654 | 364 | enable2 10007034 / disable 195 |
| `176` | Malenia's Great Rune | Isolated Divine Tower | 6655 | 364 | enable2 10007034 / disable 196 |
| `3369` | Castellan Jerren | Witchbane Ruins | 27772 | 5 | enable2 1041339255 / disable 3363 / disable2 400401 |
| `3391` | Lightseeker Hyetta | Bellum Church | 27826 | 3 | enable2 1036499205 / disable 3383 / disable2 400089 |
| `3450` | Potentate Diallos | Jarburg | 27842 | 38 | enable2 1039449302 / disable 3443 / disable2 400451 |
| `3451` | Potentate Diallos | Jarburg | 27842 | 38 | enable2 1039449302 / disable 400451 |
| `3465` | Sorceress Sellen | Witchbane Ruins | 27772 | 5 | enable2 1041339206 |
| `3566` | Preceptor Seluvis | Ranni's Rise | 27815 | 17 | enable2 1034509305 / disable 3561 |
| `3567` | Preceptor Seluvis | Seluvis's Rise | 27814 | 17 | enable2 1034509300 / disable 3561 |
| `3568` | Preceptor Seluvis | Seluvis's Rise | 27814 | 17 | enable2 1034509300 / disable 3561 |
| `3569` | Preceptor Seluvis | Seluvis's Rise | 27814 | 17 | enable2 1034509300 / disable 400148 |
| `3586` | Kenneth Haight, Limgrave Heir | Fort Haight | 27801 | 18 | enable2 1046369205 / disable 3583 / disable2 400220 |
| `3605` | Blaidd the Half-Wolf | Mistwood Ruins | 27798 | 5 | enable2 1045379206 |
| `3607` | Blaidd the Half-Wolf | Forlorn Hound Evergaol | 27792 | 9 | enable2 1044349255 |
| `3609` | Blaidd the Half-Wolf | Ranni's Rise | 27815 | 17 | enable2 1034509205 / disable 3601 |
| `3615` | Blaidd the Half-Wolf | Forlorn Hound Evergaol | 27792 | 9 | enable2 1044359258 |
| `3617` | Blaidd the Half-Wolf | Ranni's Rise | 27815 | 17 | enable2 1034509225 / disable 3603 / disable2 400158 |
| `3705` | Heartbroken Maiden | Stormhill Shack | 27774 | 6 | enable2 1041389406 / disable 3703 / disable2 400209 |
| `3747` | Ranni the Witch | Ranni's Rise | 27815 | 17 | enable2 1034509400 / disable 3741 |
| `3748` | Ranni the Witch | Ranni's Rise | 27815 | 17 | enable2 1034509400 / disable 3741 |
| `3766` | War Counselor Iji | Ranni's Rise | 27815 | 17 | enable2 1034509355 / disable 3761 |
| `3805` | Sorcerer Thops | Church of Irith | 27840 | 3 | enable2 1039399205 / disable 3803 / disable2 400360 |
| `4187` | Millicent | Gowry's Shack | 27885 | 6 | enable2 1050389262 / disable 4183 |
| `9417` | Starfall Crater | Limgrave - Fort Haight West (Post-Radahn: Meteor Impact) | 27796 | 87 | disable 1045360500 |
| `400660` | Crimson Seed Talisman +1 | Finger Ruins of Rhia - Northwest, Hanging Bell; Foot of the Jagged Peak - North of Grand Altar East Edge | 67000 | 355 | enable2 10007045 / disable 2050407000 |
| `1034500703` | Ranni's Chamber | Liurnia of the Lakes - Ranni's Rise, Seluvis's Rise | 236 | 365 | enable2 10007001 / disable 76247 |
| `1035449202` | White Mask Varré | Rose Church | 27821 | 3 | disable 3183 / disable2 400036 |
| `1037469256` | Miriel, Pastor of Vows | Church of Vows | 27830 | 3 | disable 3723 / disable2 400209 |
| `1038509202` | Rya the Scout | Grand Lift of Dectus | 27851 | 21 | disable 3423 |
| `1038519202` | Rya the Scout | Lux Ruins | 27852 | 5 | disable 3423 |
| `1039449252` | Jar-Bairn | Jarburg | 27842 | 38 | disable 400460 |
| `1039529202` | Yura, Hunter of Bloody Fingers | Second Church of Marika | 27856 | 3 | disable 1039529209 / disable2 400163 |
| `1050389202` | Sage Gowry | Gowry's Shack | 27885 | 6 | disable 4163 / disable2 400312 |
| `2051459200` | Count Ymir, High Priest | Cathedral of Manus Metyr | 86060 | 248 | — |
| `2051459700` | Swordhand of Night Jolán | Cathedral of Manus Metyr | 86060 | 248 | — |

## Secondary enable (17)

Each flag below appears in the `enable2` field. Other conditions come from the same text lines.

| Flag | Label | Location or map area | Point | Icon | Other conditions |
|---:|---|---|---|---|---|
| `1034509205` | Blaidd the Half-Wolf | Ranni's Rise | 27815 | 17 | enable 3609 / disable 3601 |
| `1034509225` | Blaidd the Half-Wolf | Ranni's Rise | 27815 | 17 | enable 3617 / disable 3603 / disable2 400158 |
| `1034509300` | Preceptor Seluvis | Seluvis's Rise | 27814 | 17 | enable 3567, 3568, 3569 / disable 3561, 400148 |
| `1034509305` | Preceptor Seluvis | Ranni's Rise | 27815 | 17 | enable 3566 / disable 3561 |
| `1034509355` | War Counselor Iji | Ranni's Rise | 27815 | 17 | enable 3766 / disable 3761 |
| `1034509400` | Ranni the Witch | Ranni's Rise | 27815 | 17 | enable 3747, 3748 / disable 3741 |
| `1036499205` | Lightseeker Hyetta | Bellum Church | 27826 | 3 | enable 3391 / disable 3383 / disable2 400089 |
| `1039399205` | Sorcerer Thops | Church of Irith | 27840 | 3 | enable 3805 / disable 3803 / disable2 400360 |
| `1039449302` | Potentate Diallos | Jarburg | 27842 | 38 | enable 3450, 3451 / disable 3443, 400451 / disable2 400451 |
| `1041339206` | Sorceress Sellen | Witchbane Ruins | 27772 | 5 | enable 3465 |
| `1041339255` | Castellan Jerren | Witchbane Ruins | 27772 | 5 | enable 3369 / disable 3363 / disable2 400401 |
| `1041389406` | Heartbroken Maiden | Stormhill Shack | 27774 | 6 | enable 3705 / disable 3703 / disable2 400209 |
| `1044349255` | Blaidd the Half-Wolf | Forlorn Hound Evergaol | 27792 | 9 | enable 3607 |
| `1044359258` | Blaidd the Half-Wolf | Forlorn Hound Evergaol | 27792 | 9 | enable 3615 |
| `1045379206` | Blaidd the Half-Wolf | Mistwood Ruins | 27798 | 5 | enable 3605 |
| `1046369205` | Kenneth Haight, Limgrave Heir | Fort Haight | 27801 | 18 | enable 3586 / disable 3583 / disable2 400220 |
| `1050389262` | Millicent | Gowry's Shack | 27885 | 6 | enable 4187 / disable 4183 |

## Secondary disable (20)

Each flag below appears in the `disable2` field. Other conditions come from the same text lines.

| Flag | Label | Location or map area | Point | Icon | Other conditions |
|---:|---|---|---|---|---|
| `400089` | Lightseeker Hyetta | Bellum Church | 27826 | 3 | enable 3391 / enable2 1036499205 / disable 3383 |
| `400158` | Blaidd the Half-Wolf | Ranni's Rise | 27815 | 17 | enable 3617 / enable2 1034509225 / disable 3603 |
| `400163` | Yura, Hunter of Bloody Fingers | Second Church of Marika | 27856 | 3 | enable 1039529202 / disable 1039529209 |
| `400209` | Heartbroken Maiden; Miriel, Pastor of Vows | Stormhill Shack; Church of Vows | 27774; 27830 | 6; 3 | enable 3705 / enable2 1041389406 / disable 3703; enable 1037469256 / disable 3723 |
| `400220` | Kenneth Haight, Limgrave Heir | Fort Haight | 27801 | 18 | enable 3586 / enable2 1046369205 / disable 3583 |
| `400312` | Sage Gowry | Gowry's Shack | 27885 | 6 | enable 1050389202 / disable 4163 |
| `400360` | Sorcerer Thops | Church of Irith | 27840 | 3 | enable 3805 / enable2 1039399205 / disable 3803 |
| `400401` | Castellan Jerren | Witchbane Ruins | 27772 | 5 | enable 3369 / enable2 1041339255 / disable 3363 |
| `400901` | Nomadic Merchant | Limgrave - Summonwater Village Outskirts (Post-Radahn: Meteor Impact) | 81443905 | 80 | enable 10007009 / disable 4723 |
| `400902` | Nomadic Merchant | Limgrave - Fort Haight West (Post-Radahn: Meteor Impact) | 81453600 | 80 | enable 10007009 / disable 4728 |
| `400903` | Nomadic Merchant | Limgrave - Coastal Cave Entrance | 81413600 | 80 | enable 10007009 / disable 4733 |
| `400907` | Isolated Merchant | Liurnia of the Lakes - South Raya Lucaria Gate | 82354500 | 80 | enable 10007009 / disable 4753 |
| `400908` | Nomadic Merchant | Liurnia of the Lakes - Southeast Ravine, Lake at Caria Manor Entrance; Bellum Highway - Bellum Church | 82364900 | 80 | enable 10007009 / disable 4758 |
| `400911` | Nomadic Merchant | Mt. Gelmir - Minor Erdtree, Seethewater Cave Entrance | 83375405 | 80 | enable 10007009 / disable 4773 |
| `400912` | Nomadic Merchant | Caelid - West Aeonia Swamp | 84483805 | 80 | enable 10007009 / disable 4778 |
| `400913` | Nomadic Merchant | Caelid - Southern Aeonia Swamp Bank | 84493700 | 80 | enable 10007009 / disable 4783 |
| `400916` | Hermit Merchant | Mountaintops of the Giants - Ancient Snow Valley Ruins, Stargazers' Ruins | 85515620 | 80 | enable 10007009 / disable 4798 |
| `400917` | Abandoned Merchant | Siofra River / Nokron | 86120215 | 80 | enable 10007009 / disable 4803 |
| `400918` | Hermit Merchant | Ainsel River / Lake of Rot | 86120100 | 80 | enable 10007009 / disable 4808 |
| `400919` | Imprisoned Merchant | Mohgwyn Palace | 86120500 | 80 | enable 10007009 / disable 4813 |

## Primary disable (1)

Each flag below appears in the `disable` field. Other conditions come from the same text lines.

| Flag | Label | Location or map area | Point | Icon | Other conditions |
|---:|---|---|---|---|---|
| `11057000` | Location caption for Erdtree Heal | Leyndell, Royal/Ashen Capital | 18201 | 359 | enable 118 / enable2 10007049 |

## Examples from the preview

These provisional definitions are already in the preview and are separate from the 77 above. Each category has two examples except Region, which has only one entry.

| Category | Flag | Preview description | Point | Icon |
|---|---:|---|---|---|
| Boss | `1052520800` | Flame Peak - Southwest Fire Giant Arena \| Fire Giant — Remembrance of the Fire Giant | 303; 745 | 365; 366 |
| Boss | `530300` | Altus Plateau - Rampartside Path, Altus Tunnel Entrance \| Ancient Dragon Lansseax — Lansseax's Glaive | 696 | 366 |
| Enemy | `10007082` | Stormveil Castle \| Living Jar — 1 Living Jar Shard — 1 Raw Meat Dumpling | 811; 9500; 9501; 9502; 9503; 9504; 9505; 9506; 9507; 9508; 9509; 9510; 61300; 61301; 61302; 61303; 61304 | 367; 351 |
| Enemy | `16007999` | Volcano Manor \| Magma Wyrm — 1 Dragon Heart | 932 | 367 |
| Gesture | `60864` | Scadu Altus \| O Mother | 56800 | 364 |
| Gesture | `60802` | Volcano Manor \| My Thanks | 6801 | 364 |
| Hostile NPC | `1042377700` | Limgrave - Agheel Lake North, Murkwater Cave Entrance \| Bloody Finger Nerijus — Reduvia | 1200 | 369 |
| Hostile NPC | `16007940` | Volcano Manor \| Inquisitor Ghiza — Ghiza's Wheel | 1210 | 369 |
| Imp Statue | `1047400570` | Caelid \| Imp Statue (1 Key) | 1421 | 370 |
| Imp Statue | `1047380570` | Caelid \| Imp Statue (2 Keys) | 1422 | 370 |
| Item | `30117020` | Deathtouched Catacombs \| Uchigatana | 12241 | 353 |
| Item | `1048387010` | Caelid - West Aeonia Swamp \| Traveler's Hat — Perfumer's Traveling Garb — Traveler's Gloves — Traveler's Slops | 6108 | 364 |
| Merchant | `4733` | Limgrave - Coastal Cave Entrance \| Nomadic Merchant | 81413600 | 80 |
| Merchant | `4813` | Mohgwyn Palace \| Imprisoned Merchant | 86120500 | 80 |
| NPC | `3423` | Grand Lift of Dectus / Lux Ruins \| Rya the Scout | 27851; 27852 | 21; 5 |
| NPC | `400460` | Jarburg \| Jar-Bairn | 27842 | 38 |
| Region | `1045360500` | Limgrave - Fort Haight West (Post-Radahn: Meteor Impact) \| Starfall Crater | 27796 | 87 |
| Scarab | `540400` | Caelid \| Teardrop Scarab — Whirl, O Flame! | 1558 | 371 |
| Scarab | `540220` | Caria Manor \| Teardrop Scarab — Carian Piercer | 1524 | 371 |
| Spiritspring | `2051470600` | Scadu Altus / Scaduview \| Spiritspring Seal | 50521; 50522 | 374 |
| Spiritspring | `2044460500` | Rauh Base / Ancient Ruins of Rauh \| Spiritspring Seal | 50500; 50501 | 374 |
| Summoning Pool | `670101` | Limgrave - Church of Elleh, Stranded Graveyard Exit \| Summoning Pool — The First Step | 401 | 375 |
| Summoning Pool | `670470` | Gaol Cave \| Summoning Pool | 492 | 375 |
