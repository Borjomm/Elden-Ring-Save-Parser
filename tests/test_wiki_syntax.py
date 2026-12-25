"""Run from the project folder with: python -m unittest"""
import random
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.data.containers import WikiSettingsContainer
from app.wiki_stuff.update_wiki_db import WikiCompileError, WikiParser
from app.wiki_stuff.wiki_engine import EldenWikiEngine, PageFile
from app.wiki_stuff.wiki_syntax import WikiSyntaxError, check_unlock_ids, is_valid_event_name, parse_condition, parse_page, parse_source_page, read_unlock_ids, resolve_names


def state(*events, items=()):
    return {"events": {i: True for i in events}, "items": {i: True for i in items}}


def render(text, *events, items=()):
    page = parse_page(text)
    assert not page.mistakes, page.mistakes
    return page.render(state(*events, items=items))


class ConditionTests(unittest.TestCase):
    def check(self, text, *events, items=()):
        return parse_condition(text).evaluate(state(*events, items=items))

    def test_single_flags(self):
        self.assertTrue(self.check("event:1", 1))
        self.assertFalse(self.check("event:1", 2))
        self.assertTrue(self.check("item:5", items=[5]))
        self.assertFalse(self.check("item:5", 5))

    def test_precedence(self):
        self.assertTrue(self.check("event:1 OR event:2 AND event:3", 1))
        self.assertFalse(self.check("(event:1 OR event:2) AND event:3", 1))
        self.assertTrue(self.check("NOT event:1 OR event:2", 1, 2))
        self.assertFalse(self.check("NOT (event:1 OR event:2)", 1, 2))
        self.assertTrue(self.check("NOT NOT event:1", 1))

    def test_case_and_spacing(self):
        self.assertTrue(self.check("  not(event:1)and EVENT:2 ", 2))

    def test_matches_python_on_random_conditions(self):
        rng = random.Random(1)

        def build(depth):
            """Returns the same condition in wiki syntax and in Python."""
            kind = rng.choice(["flag", "NOT", "AND", "OR", "()"]) if depth else "flag"
            if kind == "flag":
                i = rng.randrange(5)
                return f"event:{i}", f"v[{i}]"
            left = build(depth - 1)
            if kind == "NOT":
                return f"NOT ({left[0]})", f"(not ({left[1]}))"
            if kind == "()":
                return f"({left[0]})", f"({left[1]})"
            right = build(depth - 1)
            # No parentheses here, so that precedence gets tested as well
            return f"{left[0]} {kind} {right[0]}", f"{left[1]} {kind.lower()} {right[1]}"

        for _ in range(1000):
            wiki, python = build(5)
            for _ in range(5):
                on = [i for i in range(5) if rng.random() < 0.5]
                expected = eval(python, {"v": [i in on for i in range(5)]})
                self.assertEqual(self.check(wiki, *on), expected, wiki)

    def test_mistakes(self):
        for text, message in {
            "": "the condition is empty",
            "event:1 AND": "expected a condition after AND",
            "AND event:1": "expected a condition before AND",
            "event:1 OR AND event:2": "expected a condition after OR",
            "NOT": "expected a condition after NOT",
            "()": "expected a condition after (",
            "(event:1": '"(" is never closed',
            "event:1)": '")" has no matching "("',
            "event:1 event:2": 'expected AND or OR before "event:2"',
            "(event:1 event:2)": 'expected AND or OR before "event:2"',
            "evnt:1": '"evnt:1" is not a flag',
            "event: 1": '"event:" is not a flag',
            "event:abc": '"event:abc" is not a flag',
        }.items():
            with self.subTest(text):
                with self.assertRaises(WikiSyntaxError) as raised:
                    parse_condition(text)
                self.assertIn(message, str(raised.exception))


class RenderTests(unittest.TestCase):
    def test_block(self):
        text = "a\n{% if event:1 %}\none\n{% elif event:2 %}\ntwo\n{% else %}\nnone\n{% endif %}\nb"
        self.assertEqual(render(text, 1, 2), "a\none\nb")
        self.assertEqual(render(text, 2), "a\ntwo\nb")
        self.assertEqual(render(text), "a\nnone\nb")

    def test_nested_blocks(self):
        text = "{% if event:1 %}\n{% if event:2 %}\nboth\n{% else %}\nfirst\n{% endif %}\n{% endif %}"
        self.assertEqual(render(text, 1, 2), "both")
        self.assertEqual(render(text, 1), "first")
        self.assertEqual(render(text, 2), "")

    def test_line_ending(self):
        self.assertEqual(render("- a {% if event:1 %}  \n- b", 1), "- a\n- b")
        self.assertEqual(render("- a {% if event:1 %}\n- b"), "- b")

    def test_line_ending_keeps_indentation(self):
        self.assertEqual(render("- a\n\t- b {% if event:1 %}", 1), "- a\n\t- b")

    def test_inline(self):
        text = "He is {% if event:1 %}gone{% elif event:2 %}hurt{% else %}waiting{% endif %} here."
        self.assertEqual(render(text, 1), "He is gone here.")
        self.assertEqual(render(text, 2), "He is hurt here.")
        self.assertEqual(render(text), "He is waiting here.")

    def test_inline_nested_and_repeated(self):
        text = "{% if event:1 %}a{% if event:2 %}b{% endif %}c{% endif %}-{% if event:3 %}d{% endif %}"
        self.assertEqual(render(text, 1, 2, 3), "abc-d")
        self.assertEqual(render(text, 1), "ac-")

    def test_inline_with_line_ending(self):
        text = "- He {% if event:1 %}left{% else %}stayed{% endif %} {% if event:2 %}"
        self.assertEqual(render(text, 1, 2), "- He left")
        self.assertEqual(render(text, 1), "")

    def test_hidden_inline_line_leaves_no_gap(self):
        self.assertEqual(render("a\n{% if event:1 %}x{% endif %}\nb"), "a\nb")
        self.assertEqual(render("a\n\nb"), "a\n\nb")

    def test_quotes_and_callouts(self):
        text = "> [!note]\n> {% if event:1 %}\n> yes\n> {% else %}\n> no\n> {% endif %}"
        self.assertEqual(render(text, 1), "> [!note]\n> yes")
        self.assertEqual(render(text), "> [!note]\n> no")

    def test_tables(self):
        text = "| a | b |\n|---|---|\n| 1 | {% if event:1 OR event:2 %}x{% endif %} |\n| 2 | y | {% if event:3 %}"
        self.assertEqual(render(text, 2, 3), "| a | b |\n|---|---|\n| 1 | x |\n| 2 | y |")
        self.assertEqual(render(text), "| a | b |\n|---|---|\n| 1 |  |")

    def test_code_is_left_alone(self):
        for text in ("```\n{% if event:1 %}\n{% fi %}\n```", "~~~~md\n~~~\n{% endif %}\n~~~~", "Write `{% if event:1 %}` here", "``a ` {% x %}``"):
            with self.subTest(text):
                self.assertEqual(render(text), text)
                self.assertEqual(parse_page(text).flags, set())

    def test_condition_around_code(self):
        text = "{% if event:1 %}\n```\n{% endif %}\n```\n{% endif %}\nb"
        self.assertEqual(render(text, 1), "```\n{% endif %}\n```\nb")
        self.assertEqual(render(text), "b")

    def test_tight_tags(self):
        self.assertEqual(render("{%if event:1%}\na\n{%else%}\nb\n{%endif%}"), "b")


class PageMistakeTests(unittest.TestCase):
    def test_mistakes_and_line_numbers(self):
        for text, expected in {
            "a\n{% if event:1 %}\nb": [(2, "never closed")],
            "a\n{% endif %}": [(2, '"endif" has no matching "if"')],
            "{% else %}": [(1, '"else" has no matching "if"')],
            "{% if event:1 %}\n{% else %}\n{% else %}\n{% endif %}": [(3, 'cannot come after "else"')],
            "{% if event:1 %}\n{% else %}\n{% elif event:2 %}\n{% endif %}": [(3, 'cannot come after "else"')],
            "{% if event:1 %}\n{% else if event:2 %}\n{% endif %}": [(2, 'use "elif"')],
            "{% fi %}": [(1, "not a known tag")],
            "{% if %}\n{% endif %}": [(1, "the condition is empty")],
            "a {% if event:1 %} b": [(1, "closed on the same line")],
            "a {% endif %} b": [(1, "on this line")],
            "a {% if event:1": [(1, 'no matching "%}"')],
            "{% if event:1 AND %}\n{% endif %}\n\nx {% if evnt:2 %}": [(1, "after AND"), (4, "not a flag")],
        }.items():
            with self.subTest(text):
                mistakes = parse_page(text).mistakes
                self.assertEqual([m.line for m in mistakes], [line for line, _ in expected])
                for mistake, (_, message) in zip(mistakes, expected):
                    self.assertIn(message, mistake.message)

    def test_random_input_never_raises(self):
        rng = random.Random(2)
        pieces = ["{% if event:1 %}", "{% elif item:2 %}", "{% else %}", "{% endif %}", "{%", "%}", "`", "```", "\n", " ", "> ", "a", "- ", "{% if AND %}"]
        for _ in range(5000):
            text = "".join(rng.choices(pieces, k=rng.randrange(1, 15)))
            parse_page(text).render(state(1))


class EngineTests(unittest.TestCase):
    def test_extract_ids(self):
        ids = EldenWikiEngine.extract_all_ids("a {% if event:2 AND NOT (item:3 OR event:1) %}", ["item:9 OR event:8", "broken"])
        self.assertEqual(ids, {"events": [1, 2, 8], "items": [3, 9]})

    def test_is_unlocked(self):
        self.assertTrue(EldenWikiEngine.is_unlocked([], state()))
        self.assertTrue(EldenWikiEngine.is_unlocked(None, state()))
        self.assertTrue(EldenWikiEngine.is_unlocked(["event:1", "event:2 AND NOT event:3"], state(2)))
        self.assertFalse(EldenWikiEngine.is_unlocked(["event:1", "event:2 AND NOT event:3"], state(2, 3)))
        self.assertFalse(EldenWikiEngine.is_unlocked(["event:1 AND"], state(1)))

    def test_process_shows_mistakes(self):
        html = EldenWikiEngine.process("a {% if event:1 AND %}", state(), None, [])
        self.assertIn("line 1: expected a condition after AND", html)

    def test_read_unlock_ids(self):
        self.assertEqual(read_unlock_ids(None), [])
        self.assertEqual(read_unlock_ids("event:1"), ["event:1"])
        self.assertEqual(read_unlock_ids(["event:1", "NOT item:2"]), ["event:1", "NOT item:2"])
        for value in ([{"event": 1}], {"event": 1}, [123], [None]):
            with self.subTest(value):
                self.assertEqual(len(check_unlock_ids(read_unlock_ids(value), {})[1]), 1)


class CompileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.vault = Path(folder.name, "vault")
        self.vault.mkdir()
        self.db = Path(folder.name, "wiki.db")

    def write(self, name, text):
        self.vault.joinpath(name).write_text(text, encoding="utf-8")

    def compile(self, drop_table=True, names=None):
        parser = WikiParser(WikiSettingsContainer(self.vault.as_posix(), "", self.db.as_posix()), drop_table, names)
        try:
            return parser.parse_md()
        finally:
            parser.close()

    def rows(self):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute("SELECT filepath, conditions, unlock_ids FROM wiki_entries ORDER BY filepath").fetchall()
        finally:
            conn.close()

    def test_mistakes_leave_the_database_alone(self):
        self.write("a.md", "---\nunlock_ids:\n  - event:1 AND NOT item:2\n---\nHi {% if event:3 %}")
        self.assertEqual(self.compile(), 1)
        before = self.rows()
        self.assertEqual(before, [("a.md", '{"events": [1, 3], "items": [2]}', "event:1 AND NOT item:2")])

        self.write("b.md", "---\nunlock_ids:\n  - event: 1\n---\n\nx\n{% if event:1 %}")
        self.write("c.md", "\n\ny {% if event:1 AND %}")
        self.write("d.md", "---\nhidden: [\n---\nz")
        with self.assertRaises(WikiCompileError) as raised:
            self.compile()
        mistakes = raised.exception.mistakes
        self.assertEqual(len(mistakes), 4)
        self.assertIn("b.md, unlock_ids:", mistakes[0])
        self.assertEqual(mistakes[1], 'b.md, line 7: this "if" is never closed')
        self.assertEqual(mistakes[2], "c.md, line 3: expected a condition after AND")
        self.assertIn("d.md, could not read the page", mistakes[3])
        self.assertEqual(self.rows(), before)

    def test_failed_write_and_empty_folder_leave_the_database_alone(self):
        self.write("a.md", "one")
        self.compile()
        before = self.rows()
        with self.assertRaises(sqlite3.IntegrityError):
            self.compile(drop_table=False) # a.md is already there
        self.assertEqual(self.rows(), before)
        self.vault.joinpath("a.md").unlink()
        with self.assertRaises(WikiCompileError):
            self.compile()
        self.assertEqual(self.rows(), before)

    def test_names_are_compiled_to_ids(self):
        self.write("a.md", "---\nunlock_ids: NOT event:boss\n---\nHi {% if event:varre_dead OR event:7 %}")
        self.compile(names={"varre_dead": 3183, "boss": 9})
        self.assertEqual(self.rows(), [("a.md", '{"events": [7, 9, 3183], "items": []}', "NOT event:9")])
        page = PageFile.load(self.vault / "a.md", {"varre_dead": 3183, "boss": 9})
        self.assertEqual(page.text, "Hi {% if event:3183 OR event:7 %}")

        with self.assertRaises(WikiCompileError) as raised:
            self.compile(names={"varre_died": 3183})
        self.assertEqual(raised.exception.mistakes, [
            'a.md, unlock_ids: "boss" is not a known event name',
            'a.md, line 4: "varre_dead" is not a known event name, did you mean varre_died?'
        ])


class EventNameTests(unittest.TestCase):
    NAMES = {"varre_dead": 3183, "a": 1, "b2": 22222}

    def test_resolve(self):
        self.assertEqual(resolve_names("NOT(event:a)AND Event:Varre_Dead OR event:5", self.NAMES), "NOT(event:1)AND event:3183 OR event:5")
        for text in ("event:nope", "event:_a"):
            with self.subTest(text), self.assertRaises(WikiSyntaxError):
                resolve_names(text, self.NAMES)

    def test_valid_names(self):
        for name in ("a", "varre_dead", "boss2"):
            self.assertTrue(is_valid_event_name(name), name)
        for name in ("", "2boss", "_a", "Varre", "varre dead", "varre-dead", "варре", "a\n"):
            self.assertFalse(is_valid_event_name(name), name)

    def test_several_names_on_a_line(self):
        text = "x {% if event:b2 %}1{% elif event:a %}2{% else %}3{% endif %} y {%if event:varre_dead%}4{%endif%} {% if NOT event:b2 %}"
        page = parse_source_page(text, self.NAMES)
        self.assertEqual(page.mistakes, [])
        self.assertEqual(page.text, "x {% if event:22222 %}1{% elif event:1 %}2{% else %}3{% endif %} y {% if event:3183 %}4{%endif%} {% if NOT event:22222 %}")
        for on in ([], [1], [3183], [1, 3183], [22222]):
            self.assertEqual(page.render(state(*on)), render(page.text, *on))

    def test_code_and_plain_text_are_not_changed(self):
        text = "event:a and `{% if event:a %}`\n```\n{% if event:a %}\n```\n  {% if event:7 %}  \nx\n{% endif %}"
        self.assertEqual(parse_source_page(text, self.NAMES).text, text)

    def test_items_have_no_names(self):
        self.assertIn("is not a flag", parse_source_page("x {% if item:a %}", self.NAMES).mistakes[0].message)


if __name__ == "__main__":
    unittest.main()
