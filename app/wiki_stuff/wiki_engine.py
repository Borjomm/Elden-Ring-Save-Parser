import re
import html
import markdown
import frontmatter
from dataclasses import dataclass
from urllib.parse import quote
from pathlib import Path

from app.wiki_stuff.wiki_syntax import Flag, State, WikiSyntaxError, find_unlock_mistakes, parse_condition, parse_page, read_unlock_ids

@dataclass(frozen=True)
class PageFile:
    """A page as written on disk, split into its text and properties."""
    text: str
    hidden: str | None
    unlock_ids: list[str]
    line_offset: int # Lines taken up by the properties, to report line numbers of the actual file

    @classmethod
    def load(cls, path: Path) -> "PageFile":
        raw = path.read_text(encoding="utf-8-sig").rstrip()
        post = frontmatter.loads(raw)
        line_offset = raw[:len(raw) - len(post.content)].count("\n")
        return cls(post.content, post.metadata.get("hidden"), read_unlock_ids(post.metadata.get("unlock_ids")), line_offset) # pyright: ignore[reportArgumentType]

    def find_mistakes(self) -> list[str]:
        return EldenWikiEngine.find_mistakes(self.text, self.unlock_ids, self.line_offset)

class EldenWikiEngine:
    wikilink_pattern = re.compile(r'\[\[([^|\]]+)(?:\|([^\]]+))?\]\]')

    @classmethod
    def extract_all_ids(cls, text: str, unlock_ids: list[str] | None = None) -> dict[str, list[int]]:
        """
        Scans a page and its unlock conditions for flags and returns a dict:
        {'events': [10000800, ...], 'items': [1073749834, ...]}
        """
        flags: set[Flag] = set(parse_page(text).flags)
        for condition in unlock_ids or []:
            try:
                flags.update(parse_condition(condition).flags())
            except WikiSyntaxError:
                continue # Reported by find_mistakes
        return {
            "events": sorted(flag.id for flag in flags if flag.kind == "event"),
            "items": sorted(flag.id for flag in flags if flag.kind == "item")
        }

    @staticmethod
    def find_mistakes(text: str, unlock_ids: list[str] | None = None, line_offset: int = 0) -> list[str]:
        return find_unlock_mistakes(unlock_ids) + [f"line {mistake.line + line_offset}: {mistake.message}" for mistake in parse_page(text).mistakes]

    @staticmethod
    def is_unlocked(unlock_ids: list[str] | None, state: State) -> bool:
        """A page is unlocked if any of its unlock conditions is true, or if it has none."""
        if not unlock_ids:
            return True
        for condition in unlock_ids:
            try:
                if parse_condition(condition).evaluate(state):
                    return True
            except WikiSyntaxError:
                continue # A malformed condition never unlocks the page
        return False

    @classmethod
    def process(cls, text, state, hidden_md, unlock_ids: list[str] | None = None, line_offset: int = 0):
        def link_replacer(match):
            raw_target = match.group(1).strip()
            alias = match.group(2).strip() if match.group(2) else None
            
            # 1. Strip 'public/' if it exists
            if raw_target.startswith("public/"):
                target = raw_target.removeprefix("public/")
            else:
                target = raw_target

            # 2. If no alias was provided, default to the stripped target
            # So [[public/Radahn]] becomes "Radahn" instead of "public/Radahn"
            if not alias:
                alias = target

            safe_target = quote(target)
                
            # We use a custom 'wiki://' protocol so PySide knows it's an internal link
            return f"[{alias}](wiki:{safe_target})"
        mistakes = cls.find_mistakes(text, unlock_ids, line_offset)
        if mistakes:
            items = "".join(f"<li>{html.escape(mistake)}</li>" for mistake in mistakes)
            return f"<h2 style='color:red;'>This page has mistakes</h2><ul>{items}</ul>"

        if not cls.is_unlocked(unlock_ids, state):
            text = f"# This page is locked!\n{hidden_md}"
        else:
            text = parse_page(text).render(state)
        text = cls.wikilink_pattern.sub(link_replacer, text)

        return markdown.markdown(text, extensions=['fenced_code', 'tables'])
