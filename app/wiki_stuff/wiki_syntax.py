"""
The wiki's condition syntax: {% if event:1 AND NOT item:2 %} ... {% endif %}
See docs/wiki-syntax.md for the author's guide.

Authors can write event:some_name instead of an ID. Names are replaced by IDs when a page is
read from disk, so compiled pages and the running app only ever deal with IDs.

parse_condition() reads a single condition, parse_page() reads a whole page.
"""
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from difflib import get_close_matches
from functools import lru_cache

State = dict[str, dict[int, bool]]  # {"events": {id: bool}, "items": {id: bool}}


class WikiSyntaxError(ValueError):
    """A malformed condition."""


# ================= CONDITIONS =================

@dataclass(frozen=True)
class Flag:
    kind: str  # "event" or "item"
    id: int

    def evaluate(self, state: State) -> bool:
        return bool(state.get(f"{self.kind}s", {}).get(self.id, False))

    def flags(self) -> Iterator["Flag"]:
        yield self


@dataclass(frozen=True)
class Not:
    operand: "Condition"

    def evaluate(self, state: State) -> bool:
        return not self.operand.evaluate(state)

    def flags(self) -> Iterator[Flag]:
        yield from self.operand.flags()


@dataclass(frozen=True)
class And:
    operands: tuple["Condition", ...]

    def evaluate(self, state: State) -> bool:
        return all(operand.evaluate(state) for operand in self.operands)

    def flags(self) -> Iterator[Flag]:
        for operand in self.operands:
            yield from operand.flags()


@dataclass(frozen=True)
class Or:
    operands: tuple["Condition", ...]

    def evaluate(self, state: State) -> bool:
        return any(operand.evaluate(state) for operand in self.operands)

    def flags(self) -> Iterator[Flag]:
        for operand in self.operands:
            yield from operand.flags()


Condition = Flag | Not | And | Or
NEVER = Or(())  # Stands in for a condition that could not be read


class _ConditionParser:
    """NOT binds tightest, then AND, then OR."""
    TOKEN = re.compile(r"[()]|[^\s()]+")
    FLAG = re.compile(r"(event|item):([0-9]+)", re.IGNORECASE)
    KEYWORDS = ("AND", "OR", "NOT")

    def __init__(self, text: str):
        self.tokens = [t.upper() if t.upper() in self.KEYWORDS else t for t in self.TOKEN.findall(text)]
        self.position = 0

    def parse(self) -> Condition:
        if not self.tokens:
            raise WikiSyntaxError("the condition is empty")
        condition = self._or()
        token = self._peek()
        if token == ")":
            raise WikiSyntaxError('")" has no matching "("')
        if token is not None:
            raise WikiSyntaxError(f'expected AND or OR before "{token}"')
        return condition

    def _peek(self) -> str | None:
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def _accept(self, token: str) -> bool:
        if self._peek() != token:
            return False
        self.position += 1
        return True

    def _or(self) -> Condition:
        operands = [self._and()]
        while self._accept("OR"):
            operands.append(self._and())
        return operands[0] if len(operands) == 1 else Or(tuple(operands))

    def _and(self) -> Condition:
        operands = [self._not()]
        while self._accept("AND"):
            operands.append(self._not())
        return operands[0] if len(operands) == 1 else And(tuple(operands))

    def _not(self) -> Condition:
        if self._accept("NOT"):
            return Not(self._not())
        return self._primary()

    def _primary(self) -> Condition:
        token = self._peek()
        if token is None or token in (")", "AND", "OR"):
            if self.position > 0:
                raise WikiSyntaxError(f"expected a condition after {self.tokens[self.position - 1]}")
            raise WikiSyntaxError(f"expected a condition before {token}")
        self.position += 1
        if token == "(":
            condition = self._or()
            if self._peek() not in (")", None):
                raise WikiSyntaxError(f'expected AND or OR before "{self._peek()}"')
            if not self._accept(")"):
                raise WikiSyntaxError('"(" is never closed')
            return condition
        match = self.FLAG.fullmatch(token)
        if match is None:
            raise WikiSyntaxError(f'"{token}" is not a flag, write event:ID, event:name or item:ID without spaces')
        return Flag(match.group(1).lower(), int(match.group(2)))


@lru_cache(maxsize=1024)
def parse_condition(text: str) -> Condition:
    """Raises WikiSyntaxError if the condition is malformed."""
    return _ConditionParser(text).parse()


# ================= EVENT NAMES =================

Names = dict[str, int]  # Event names and their IDs
NAME_REFERENCE = re.compile(r"(?<![^\s()])event:([a-z_]\w*)(?![^\s()])", re.IGNORECASE)


def is_valid_event_name(name: str) -> bool:
    """Names start with a letter, so that they can't be mistaken for an ID."""
    return re.fullmatch(r"[a-z][a-z0-9_]*", name) is not None


def resolve_names(condition: str, names: Names) -> str:
    """Replaces event names with their IDs. Raises WikiSyntaxError if a name is unknown."""
    def replace(match: re.Match) -> str:
        name = match.group(1).lower()
        if name not in names:
            close = get_close_matches(name, names, n=1)
            hint = f", did you mean {close[0]}?" if close else ""
            raise WikiSyntaxError(f'"{match.group(1)}" is not a known event name{hint}')
        return f"event:{names[name]}"
    return NAME_REFERENCE.sub(replace, condition)


# ================= PAGES =================

@dataclass(frozen=True)
class Mistake:
    line: int  # Counted from 1
    message: str


@dataclass
class Choice:
    """An if/elif/else chain. The first branch whose condition is true gets rendered."""
    line: int
    branches: list[tuple[Condition | None, list]] = field(default_factory=list)  # None is for "else"

    @property
    def has_else(self) -> bool:
        return self.branches[-1][0] is None

    def pick(self, state: State) -> list:
        for condition, body in self.branches:
            if condition is None or condition.evaluate(state):
                return body
        return []


@dataclass
class Line:
    parts: list  # Text, or a Choice whose branches hold more parts
    condition: Condition | None = None  # From an "if" at the end of the line


@dataclass
class Page:
    body: list  # Lines, or Choices whose branches hold more of the same
    flags: set[Flag]
    mistakes: list[Mistake]
    text: str  # The page's markdown, with event names replaced by IDs

    def render(self, state: State) -> str:
        """Returns plain markdown with every condition resolved."""
        return "\n".join(self._render_body(self.body, state))

    def _render_body(self, body: list, state: State) -> Iterator[str]:
        for node in body:
            if isinstance(node, Choice):
                yield from self._render_body(node.pick(state), state)
            elif node.condition is None or node.condition.evaluate(state):
                text = self._render_parts(node.parts, state)
                # A line that only held hidden text should not leave a blank line behind
                if text.strip() or not any(isinstance(part, Choice) for part in node.parts):
                    yield text

    def _render_parts(self, parts: list, state: State) -> str:
        return "".join(self._render_parts(part.pick(state), state) if isinstance(part, Choice) else part for part in parts)


@dataclass(frozen=True)
class _Tag:
    start: int
    end: int
    keyword: str
    argument: str


class _PageParser:
    TAG = re.compile(r"\{%(.*?)%\}")
    TAG_CONTENT = re.compile(r"(\w*)\s*(.*)")
    CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)")
    FENCE = re.compile(r"[\s>]*(`{3,}|~{3,})(.*)")
    ONLY_QUOTE_MARKS = re.compile(r"[\s>]*")
    KEYWORDS = ("if", "elif", "else", "endif")

    def __init__(self, text: str, names: Names):
        self.lines = text.splitlines()
        self.resolved_lines = self.lines.copy()
        self.names = names
        self.line_number = 0
        self.flags: set[Flag] = set()
        self.mistakes: list[Mistake] = []

    def parse(self) -> Page:
        root: list = []
        open_blocks: list[Choice] = []
        fence = ""

        for self.line_number, text in enumerate(self.lines, start=1):
            body = open_blocks[-1].branches[-1][1] if open_blocks else root

            # Code blocks are kept as they are, tags included
            match = self.FENCE.fullmatch(text)
            if fence:
                if match and match.group(1).startswith(fence) and not match.group(2).strip():
                    fence = ""
                body.append(Line([text]))
                continue
            if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
                fence = match.group(1)
                body.append(Line([text]))
                continue

            tags = self._find_tags(text)
            if len(tags) == 1 and self.ONLY_QUOTE_MARKS.fullmatch(text[:tags[0].start] + text[tags[0].end:]):
                self._apply_block_tag(tags[0], open_blocks, body)
            else:
                body.append(self._parse_line(text, tags))

        for block in open_blocks:
            self._add_mistake('this "if" is never closed', block.line)
        self.mistakes.sort(key=lambda mistake: mistake.line)
        return Page(root, self.flags, self.mistakes, "\n".join(self.resolved_lines))

    def _add_mistake(self, message: str, line: int | None = None):
        self.mistakes.append(Mistake(line or self.line_number, message))

    def _find_tags(self, text: str) -> list[_Tag]:
        code = [match.span() for match in self.CODE_SPAN.finditer(text)]

        def in_code(position: int) -> bool:
            return any(start <= position < end for start, end in code)

        tags = []
        leftover = 0
        for match in self.TAG.finditer(text):
            if in_code(match.start()):
                continue
            self._check_unfinished_tag(text, leftover, match.start(), in_code)
            leftover = match.end()
            keyword, argument = self.TAG_CONTENT.fullmatch(match.group(1).strip()).groups() # pyright: ignore[reportOptionalMemberAccess]
            keyword = keyword.lower()
            if keyword not in self.KEYWORDS:
                self._add_mistake(f"{match.group()} is not a known tag, use if, elif, else or endif")
                continue
            if argument and keyword in ("else", "endif"):
                hint = ', use "elif" to add a condition' if keyword == "else" else ""
                self._add_mistake(f'"{keyword}" does not take a condition{hint}')
            tags.append(_Tag(match.start(), match.end(), keyword, argument))
        self._check_unfinished_tag(text, leftover, len(text), in_code)
        return tags

    def _check_unfinished_tag(self, text: str, start: int, end: int, in_code):
        position = text.find("{%", start, end)
        while position != -1:
            if not in_code(position):
                self._add_mistake('"{%" has no matching "%}" on the same line')
                return
            position = text.find("{%", position + 2, end)

    def _read_condition(self, tag: _Tag) -> Condition:
        try:
            argument = resolve_names(tag.argument, self.names)
            condition = parse_condition(argument)
        except WikiSyntaxError as e:
            self._add_mistake(str(e))
            return NEVER
        if argument != tag.argument:
            # Count from the end of the line, because earlier tags may have changed its length already
            index = self.line_number - 1
            line, length = self.resolved_lines[index], len(self.lines[index])
            start, end = len(line) - (length - tag.start), len(line) - (length - tag.end)
            self.resolved_lines[index] = f"{line[:start]}{{% {tag.keyword} {argument} %}}{line[end:]}"
        self.flags.update(condition.flags())
        return condition

    def _add_branch(self, choice: Choice, tag: _Tag):
        """Handles elif and else."""
        condition = self._read_condition(tag) if tag.keyword == "elif" else None
        if choice.has_else:
            self._add_mistake(f'"{tag.keyword}" cannot come after "else"')
        choice.branches.append((condition, []))

    def _apply_block_tag(self, tag: _Tag, open_blocks: list[Choice], body: list):
        if tag.keyword == "if":
            block = Choice(self.line_number, [(self._read_condition(tag), [])])
            body.append(block)
            open_blocks.append(block)
        elif not open_blocks:
            self._add_mistake(f'"{tag.keyword}" has no matching "if"')
        elif tag.keyword == "endif":
            open_blocks.pop()
        else:
            self._add_branch(open_blocks[-1], tag)

    def _parse_line(self, text: str, tags: list[_Tag]) -> Line:
        root: list = []
        open_choices: list[Choice] = []
        position = 0

        def parts() -> list:
            return open_choices[-1].branches[-1][1] if open_choices else root

        for tag in tags:
            is_last = tag is tags[-1] and not text[tag.end:].strip()
            if tag.keyword == "if" and is_last and not open_choices:
                # An "if" that ends the line applies to all of it
                root.append(text[position:tag.start].rstrip())
                return Line(root, self._read_condition(tag))

            parts().append(text[position:tag.start])
            position = tag.end
            if tag.keyword == "if":
                choice = Choice(self.line_number, [(self._read_condition(tag), [])])
                parts().append(choice)
                open_choices.append(choice)
            elif not open_choices:
                self._add_mistake(f'"{tag.keyword}" has no matching "if" on this line, put it on a line of its own to end a block')
            elif tag.keyword == "endif":
                open_choices.pop()
            else:
                self._add_branch(open_choices[-1], tag)

        parts().append(text[position:])
        if open_choices:
            self._add_mistake('"if" must be closed on the same line, or be the last thing on it')
        return Line(root)


def parse_source_page(text: str, names: Names) -> Page:
    """Reads a page as its author wrote it. Anything wrong with it is listed in its mistakes."""
    return _PageParser(text, names).parse()


@lru_cache(maxsize=64)
def parse_page(text: str) -> Page:
    """Reads a page whose event names were already replaced by IDs."""
    return _PageParser(text, {}).parse()


# ================= PAGE PROPERTIES =================

def read_unlock_ids(value) -> list[str]:
    """
    Turns the unlock_ids property into a list of conditions, whatever YAML made of it.
    Entries that make no sense are kept as text, so that check_unlock_ids() can report them.
    """
    if value is None:
        return []
    entries = value if isinstance(value, list) else [value]
    result = []
    for entry in entries:
        if isinstance(entry, dict): # YAML reads "event: 1" as a dictionary
            entry = " ".join(f"{key}: {val}" for key, val in entry.items())
        result.append("" if entry is None else str(entry))
    return result


def check_unlock_ids(unlock_ids: list[str] | None, names: Names) -> tuple[list[str], list[str]]:
    """Returns the conditions with names replaced by IDs, and a list of mistakes."""
    resolved = []
    mistakes = []
    for condition in unlock_ids or []:
        try:
            condition = resolve_names(condition, names)
            parse_condition(condition)
        except WikiSyntaxError as e:
            mistakes.append(f"unlock_ids: {e}")
        resolved.append(condition)
    return resolved, mistakes
