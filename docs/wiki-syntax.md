# Wiki syntax

Wiki pages are normal Obsidian notes. Conditions inside `{% %}` tags decide what the app shows, based on the loaded character. Obsidian shows the tags as plain text.

## Conditions

| Write | True when |
|---|---|
| `event:123` | event flag 123 is on |
| `event:varre_dead` | the event named `varre_dead` is on |
| `item:123` | the character has item 123 |
| `NOT event:1` | event 1 is off |
| `event:1 AND item:2` | both are true |
| `event:1 OR event:2` | at least one is true |

`NOT` is applied first, then `AND`, then `OR`. Use parentheses to change that: `(event:1 OR event:2) AND NOT item:3`.

Don't put spaces around the colon.

## Event names

Give an event a name in the app's Events tab: type its ID into the search box, press Enter, fill in "Name" and submit. Names use lowercase English letters, digits and underscores, and start with a letter. Each name belongs to one event. Items don't have names yet.

Names are replaced by IDs when the wiki is compiled. If you rename an event, update the pages that use the old name. The compiler lists them for you.

## Where to put tags

**Blocks.** Each tag goes on its own line. `elif` and `else` are optional.

```
{% if event:3180 AND NOT event:3183 %}
Friendly
{% elif event:3181 %}
Hostile
{% else %}
Unknown
{% endif %}
```

**End of a line.** The condition applies to that line only, and needs no `endif`.

```
- First dialogue {% if event:1042369206 %}
- Second dialogue {% if event:1042369207 %}
```

**Inside a line.** Everything must be closed on the same line.

```
He is {% if event:3183 %}gone{% else %}waiting{% endif %} by the grace.
```

Tags inside code blocks and `inline code` are ignored.

Don't indent the text inside a block to make it look nested. Markdown turns indented text into a code block, in Obsidian too.

## Locked pages

```yaml
---
hidden: Reach 'The First Step' site of grace to unlock this page!
unlock_ids:
  - event:18000021
  - item:555 AND NOT event:200
---
```

The page unlocks when **any** entry in `unlock_ids` is true. Until then the app hides it from the list, and shows the `hidden` text if it's opened through a link. A page without `unlock_ids` is always unlocked.

## Compiling

Run `compile_wiki.bat`. If any page has a mistake, you get a list with files and line numbers, and the database stays as it was.
