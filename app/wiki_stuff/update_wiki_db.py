
import sqlite3
import re
import json
from urllib.parse import quote
from pathlib import Path
from yaml import YAMLError

from app.wiki_stuff.wiki_engine import EldenWikiEngine, PageFile
from app.infrastructure.settings_repository import SettingsRepository
from app.data.containers import WikiSettingsContainer
from app.data.consts import MAIN_DB_PATH
from app.util.db import load_event_names

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFormLayout, QVBoxLayout, QDialogButtonBox, QLineEdit, QPushButton, QMessageBox, QApplication, QCheckBox

class WikiCompileError(Exception):
    """Lists everything that has to be fixed before the wiki can be compiled."""
    def __init__(self, mistakes: list[str]):
        super().__init__("\n".join(mistakes))
        self.mistakes = mistakes

class WikiParser:
    wikilink_pattern = re.compile(r'\[\[([^|\]]+)(?:\|([^\]]+))?\]\]')
    def __init__(self, settings: WikiSettingsContainer, drop_table: bool = False, event_names: dict[str, int] | None = None):
        self.conn = sqlite3.connect(settings.db_path)
        self.folder_path = Path(settings.root_path, settings.parse_path)
        self.files = self.folder_path.rglob("*.md")
        self.strip_str = settings.parse_path
        self.drop_table = drop_table
        self.event_names = event_names or {}

    def _link_replacer(self, match):
        raw_target = match.group(1).strip()
        alias = match.group(2).strip() if match.group(2) else None
            
        # 1. Strip 'public/' if it exists
        if raw_target.startswith(self.strip_str):
            target = raw_target.removeprefix(self.strip_str)
        else:
            target = raw_target

        # 2. If no alias was provided, default to the stripped target
        # So [[public/Radahn]] becomes "Radahn" instead of "public/Radahn"
        if not alias:
            alias = target
        safe_target = quote(target)
        # We use a custom 'wiki://' protocol so PySide knows it's an internal link
        return f"[{alias}](wiki:{safe_target})"

    def make_table(self):
        if self.drop_table:
            self.conn.execute("DROP TABLE IF EXISTS wiki_entries")
        self.conn.execute("""
CREATE TABLE IF NOT EXISTS wiki_entries (
filepath TEXT PRIMARY KEY,
name TEXT NOT NULL,
markdown TEXT,
hidden_markdown TEXT,
conditions TEXT,
unlock_ids TEXT)
""")

    def parse_md(self):
        """Either writes every page or, if anything is wrong, leaves the database as it was."""
        query = self._parse_files()
        self.conn.execute("BEGIN")
        try:
            self.make_table()
            self.conn.executemany("""
INSERT INTO wiki_entries (filepath, name, markdown, hidden_markdown, conditions, unlock_ids) VALUES (?, ?, ?, ?, ?, ?)
""", query)
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return len(query)

    def close(self):
        self.conn.close()

    def _parse_files(self):
        rows = []
        mistakes = []
        for path in self.files:
            print(f"Parsing {path}")
            save_path = path.relative_to(self.folder_path).as_posix()
            try:
                page = PageFile.load(path, self.event_names)
            except (YAMLError, UnicodeDecodeError) as e:
                mistakes.append(f"{save_path}, could not read the page: {e}")
                continue
            mistakes.extend(f"{save_path}, {mistake}" for mistake in page.mistakes)
            rows.append(self._make_row(save_path, path.stem, page))
        if mistakes:
            raise WikiCompileError(mistakes)
        if not rows:
            raise WikiCompileError([f"No .md files found in {self.folder_path}"])
        return rows

    def _make_row(self, save_path: str, name: str, page: PageFile):
        current_markdown = self.wikilink_pattern.sub(self._link_replacer, page.text)
        event_dict = EldenWikiEngine.extract_all_ids(current_markdown, page.unlock_ids)
        return (save_path, name, current_markdown, page.hidden, json.dumps(event_dict), ",".join(page.unlock_ids))
    
class UpdateUI(QDialog):
    def __init__(self, container: WikiSettingsContainer):
        super().__init__()
        self.setWindowTitle("Database Compiler")
        self.resize(600, 150)
        self.settings = SettingsRepository()
        self.container = container
        change_settings_button = QPushButton("Change settings...")
        change_settings_button.clicked.connect(self.change_container)
        self.root_line = QLineEdit(container.root_path, readOnly=True)
        self.parse_line = QLineEdit(container.parse_path, readOnly=True)
        self.db_line = QLineEdit(container.db_path, readOnly=True)
        self.drop_table_checkbox = QCheckBox()
        self.drop_table_checkbox.setChecked(True)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.parse_into_db)
        buttons.rejected.connect(self.reject)

        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()
        form_layout.addRow("Obsidian vault folder", self.root_line)
        form_layout.addRow("Parsing folder", self.parse_line)
        form_layout.addRow("Output path", self.db_line)
        form_layout.addRow("Replace old data", self.drop_table_checkbox)

        main_layout.addWidget(change_settings_button)
        main_layout.addLayout(form_layout)
        main_layout.addWidget(buttons)

    def parse_into_db(self):
        drop_table = self.drop_table_checkbox.isChecked()
        result = QMessageBox.StandardButton.Ok
        if self.container.db_path == MAIN_DB_PATH:
            msg = "You are about to overwrite the main database table!" if drop_table else "You are about to commit to the main database table!"
            result = QMessageBox.question(
                self,
                "Confirm Action",
                msg + " Make sure to backup your database before clicking 'Ok'.",
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
            )
        if result == QMessageBox.StandardButton.Ok:
            try:
                parser = WikiParser(self.container, drop_table, self._load_event_names())
                try:
                    num_files = parser.parse_md()
                finally:
                    parser.close()
                QMessageBox.information(self, "Success", f"The database has been updated successfully, {num_files} {'written' if drop_table else 'added'}.")
                self.accept()
            except WikiCompileError as e:
                self._show_mistakes(e.mistakes) # Stay open, so the user can fix them and try again
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Error while parsing the database:\n{e}")
                self.reject()

    def _load_event_names(self) -> dict[str, int]:
        # Always from the main database, the output may be another file
        conn = sqlite3.connect(MAIN_DB_PATH)
        try:
            return load_event_names(conn)
        finally:
            conn.close()

    def _show_mistakes(self, mistakes: list[str], max_shown: int = 15):
        print("\n".join(mistakes))
        shown = mistakes[:max_shown]
        if len(mistakes) > max_shown:
            shown.append(f"...and {len(mistakes) - max_shown} more")
        msg = QMessageBox(QMessageBox.Icon.Critical, "Nothing was compiled", "Fix these mistakes and try again. The database was not changed.\n\n" + "\n".join(shown), parent=self)
        msg.setTextFormat(Qt.TextFormat.PlainText)
        if len(mistakes) > max_shown:
            msg.setDetailedText("\n".join(mistakes))
        msg.exec()

    def change_container(self):
        container = self.settings.prompt_wiki_settings()
        if not container:
            return
        self.container = container
        self.root_line.setText(container.root_path)
        self.parse_line.setText(container.parse_path)
        self.db_line.setText(container.db_path)


def main():
    app = QApplication()
    app.setStyle("Fusion")
    settings = SettingsRepository()
    container = settings.get_or_prompt_wiki_settings()
    if not container:
        return
    parser = UpdateUI(container)
    parser.exec()
            

if __name__ == "__main__":
    main()