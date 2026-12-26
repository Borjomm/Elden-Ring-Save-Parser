import os
import sqlite3
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QRadioButton, QVBoxLayout,
)

from app.data.containers import ResearchPreferences


class PreferencesDialog(QDialog):
    def __init__(self, parent, prefs: ResearchPreferences, apply_preferences):
        super().__init__(parent)
        self.apply_preferences = apply_preferences
        self.setWindowTitle("Preferences")
        self.setMinimumWidth(530)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<h2>Event Research</h2>"))

        logging = QGroupBox("Logging")
        options = QVBoxLayout(logging)
        self.events = QCheckBox("Log event changes")
        self.skip = QCheckBox("Skip reset flags when logging events")
        self.items = QCheckBox("Log item changes to the console")
        options.addWidget(self.events)
        options.addWidget(self.skip)
        options.addWidget(self.items)
        layout.addWidget(logging)

        images = QGroupBox("Screenshots")
        capture = QVBoxLayout(images)
        self.capture = QCheckBox("Capture the entire primary screen for each logged batch")
        capture.addWidget(self.capture)
        self.folder = QLineEdit(str(Path(prefs.screenshot_folder).absolute()) if prefs.screenshot_folder else "")
        self.folder_button = QPushButton("Browse…")
        self.folder_button.clicked.connect(self.browse_folder)
        folders = QHBoxLayout()
        folders.addWidget(self.folder)
        folders.addWidget(self.folder_button)
        capture.addLayout(folders)
        layout.addWidget(images)

        definitions = QGroupBox("Event definitions")
        destination = QVBoxLayout(definitions)
        self.main = QRadioButton("Main database (gamedata.db)")
        self.separate = QRadioButton("Separate database")
        destination.addWidget(self.main)
        destination.addWidget(self.separate)
        self.path = QLineEdit(prefs.definitions_path)
        self.path.setPlaceholderText("Choose an existing dictionary or a new SQLite file")
        self.path_button = QPushButton("Browse…")
        self.path_button.clicked.connect(self.browse_database)
        files = QHBoxLayout()
        files.addWidget(self.path)
        files.addWidget(self.path_button)
        destination.addLayout(files)
        help_text = QLabel("In separate mode, the Events tab reads separate entries first and falls back "
                           "to main. Submit writes only to the separate file. The wiki always uses main.")
        help_text.setWordWrap(True)
        destination.addWidget(help_text)
        layout.addWidget(definitions)

        self.events.setChecked(prefs.event_logging)
        self.skip.setChecked(prefs.skip_reset_flags)
        self.items.setChecked(prefs.item_logging)
        self.capture.setChecked(prefs.capture_screenshots)
        self.separate.setChecked(prefs.separate_definitions)
        self.main.setChecked(not prefs.separate_definitions)
        for option in (self.events, self.capture, self.separate):
            option.toggled.connect(self.update_controls)
        self.update_controls()

        button = QDialogButtonBox.StandardButton
        buttons = QDialogButtonBox(button.Ok | button.Apply | button.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(button.Apply).clicked.connect(self.apply)
        layout.addWidget(buttons)

    def update_controls(self):
        logging = self.events.isChecked()
        self.skip.setEnabled(logging)
        self.capture.setEnabled(logging)
        for widget in (self.folder, self.folder_button):
            widget.setEnabled(logging and self.capture.isChecked())
        for widget in (self.path, self.path_button):
            widget.setEnabled(self.separate.isChecked())

    def browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Screenshot folder", self.folder.text())
        if folder:
            self.folder.setText(folder)

    def browse_database(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Select or create event dictionary", self.path.text(),
            "SQLite databases (*.db *.sqlite *.sqlite3);;All files (*)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if path:
            self.path.setText(path)

    def apply(self) -> bool:
        try:
            folder = self.folder.text().strip()
            if self.folder.isEnabled():
                if not folder or not Path(folder).is_dir() or not os.access(folder, os.W_OK):
                    raise ValueError("Choose an existing writable screenshot folder.")
                folder = str(Path(folder).resolve())
            path = self.path.text().strip()
            if self.separate.isChecked() and path:
                path = str(Path(path).resolve())
            prefs = ResearchPreferences(
                event_logging=self.events.isChecked(), skip_reset_flags=self.skip.isChecked(),
                item_logging=self.items.isChecked(), capture_screenshots=self.capture.isChecked(),
                screenshot_folder=folder, separate_definitions=self.separate.isChecked(),
                definitions_path=path,
            )
            self.apply_preferences(prefs)
        except (ValueError, OSError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Cannot apply preferences", str(exc))
            return False
        self.path.setText(path)
        self.folder.setText(folder)
        return True

    def accept(self):
        if self.apply():
            super().accept()
