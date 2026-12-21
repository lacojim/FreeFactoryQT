#!/usr/bin/env python3
"""Reusable FreeFactory linear audio/video filter editor; standalone CLI."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from PyQt6 import uic
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import QApplication, QDialog, QListWidgetItem, QMessageBox

from ffmpeg_db import get_filter_choices


FILTER_NAME = re.compile(r"[A-Za-z0-9_-]+(?:@[A-Za-z0-9_.-]+)?")


def split_filters(text):
    """Split a simple linear filter chain without changing any token's text.

    FFmpeg treats single quotes and unquoted backslashes as escapes. Do not
    split on commas inside those constructs. Complex graphs are deliberately
    rejected instead of being silently mangled.
    """
    if not text:
        return []
    tokens = []
    start = 0
    quoted = False
    escaped = False
    for i, char in enumerate(text):
        if escaped:
            escaped = False
        elif quoted:
            if char == "'":
                quoted = False
        elif char == "\\":
            escaped = True
        elif char == "'":
            quoted = True
        elif char in ";[]":
            raise ValueError("Complex filtergraphs are not supported by this editor.")
        elif char == ",":
            tokens.append(text[start:i])
            start = i + 1
    if quoted or escaped:
        raise ValueError("Unterminated quote or escape in filter chain.")
    tokens.append(text[start:])
    for token in tokens:
        name = token.partition("=")[0].strip()
        if not FILTER_NAME.fullmatch(name):
            raise ValueError(f"Invalid or unsupported filter name: {name!r}")
    return tokens


def get_filter_help(name, executable="ffmpeg"):
    """Return the installed FFmpeg's detailed help for a single filter.

    FFmpeg can report an unknown filter with a successful exit code, so
    verify that the output actually describes the requested filter.
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        return ""
    try:
        result = subprocess.run(
            [str(executable), "-hide_banner", "-h", f"filter={name}"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            env={**os.environ, "LC_ALL": "C"}, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    output = result.stdout.strip()
    if result.returncode or not re.search(
            r"^Filter " + re.escape(name) + r"\s*$", output, re.MULTILINE):
        return ""
    return output


class FilterBuilder(QDialog):
    def __init__(self, media, current="", parent=None, *, db_path=None,
                 ui_path=None, ffmpeg="ffmpeg"):
        super().__init__(parent)
        uic.loadUi(str(ui_path or Path(__file__).resolve().with_name(
            "FiltersEditor.ui")), self)
        self.media = media.lower()
        self.setWindowTitle(f"Filter Builder — {self.media.capitalize()}")
        self.choices = get_filter_choices(self.media, db_path=db_path)
        self.original = current
        self.selected = split_filters(current)
        self._active_row = None
        self.ffmpeg = ffmpeg
        self._help_cache = {}

        # We own the moves, just as in FlagBuilder. CopyAction prevents Qt
        # from deleting items again after our event handler processes a drop.
        for widget in (self.availableFilters, self.selectedFilters):
            widget.viewport().installEventFilter(self)
            widget.installEventFilter(self)
            widget.itemDoubleClicked.connect(
                lambda item, w=widget: self._double_click(w, item))

        self.availableFilters.addItems(list(self.choices))
        self.availableFilters.currentItemChanged.connect(self._available_changed)
        self.availableFilters.itemClicked.connect(self._describe_available)
        self.selectedFilters.currentItemChanged.connect(self._selected_changed)
        self.selectedFilters.itemClicked.connect(self._describe_selected)
        self.filterParameters.textEdited.connect(self._parameters_edited)
        self.buttonClearAll.clicked.connect(self._clear)
        self._refresh(0 if self.selected else None)
        # Set the actual initial focus, not merely the highlighted row.
        if not self.selected:
            self.availableFilters.setFocus(Qt.FocusReason.OtherFocusReason)

    def _description(self, token):
        name = token.partition("=")[0].strip().partition("@")[0]
        if not name:
            return ""
        if name not in self._help_cache:
            self._help_cache[name] = get_filter_help(name, self.ffmpeg)
        help_text = self._help_cache[name]
        if help_text:
            return help_text
        description = self.choices.get(name, "Existing manual or unavailable filter.")
        return description + "\n\nDetailed FFmpeg help unavailable."

    def _set_description(self, description):
        # Preserve the scroll position when selecting another instance of
        # the same filter. The scrollable editor already holds the full help.
        if self.filterDescription.toPlainText() != description:
            self.filterDescription.setPlainText(description)

    def _available_changed(self, item, previous):
        # Qt may initialize or change a current item in an unfocused list.
        # Such a change must not overwrite the active selected parameters.
        if item is not None and self.availableFilters.hasFocus():
            self._describe_available(item)

    def _describe_available(self, item):
        self._active_row = None
        self.filterParameters.setReadOnly(True)
        self.filterParameters.clear()
        self._set_description(self._description(item.text()))

    def _selected_changed(self, item, previous):
        if self.selectedFilters.hasFocus():
            self._describe_selected(item)

    def _describe_selected(self, item):
        row = self.selectedFilters.row(item) if item is not None else -1
        if not 0 <= row < len(self.selected):
            self._active_row = None
            self.filterParameters.setReadOnly(True)
            self.filterParameters.clear()
            self._set_description("")
            return
        self._active_row = row
        token = self.selected[row]
        self._set_description(self._description(token))
        self.filterParameters.setText(token.partition("=")[2])
        self.filterParameters.setReadOnly(False)

    def _refresh(self, active=None):
        # Keep all available filters visible: duplicates are permitted.
        previous = self.selectedFilters.blockSignals(True)
        try:
            self.selectedFilters.clear()
            for token in self.selected:
                item = QListWidgetItem(token)
                item.setToolTip(token)
                self.selectedFilters.addItem(item)
            if active is not None and 0 <= active < len(self.selected):
                self.selectedFilters.setCurrentRow(active)
        finally:
            self.selectedFilters.blockSignals(previous)
        self.filtersPreview.setText(self.filters())
        if active is not None and 0 <= active < len(self.selected):
            self.selectedFilters.setFocus(Qt.FocusReason.OtherFocusReason)
        self._describe_selected(self.selectedFilters.currentItem())

    def _parameters_edited(self, parameters):
        row = self._active_row
        if row is None or not 0 <= row < len(self.selected):
            return
        # Keep parameters with this particular instance, not the filter name.
        name = self.selected[row].partition("=")[0]
        token = name + "=" + parameters if parameters else name
        self.selected[row] = token
        item = self.selectedFilters.item(row)
        item.setText(token)
        item.setToolTip(token)
        self.filtersPreview.setText(self.filters())

    def _clear(self):
        self.selected.clear()
        self._refresh()

    def _double_click(self, widget, item):
        if widget is self.availableFilters:
            self.selected.append(item.text())
            self._refresh(len(self.selected) - 1)
        else:
            row = widget.row(item)
            self.selected.pop(row)
            self._refresh(min(row, len(self.selected) - 1)
                          if self.selected else None)

    def eventFilter(self, watched, event):
        # Keyboard/tab navigation can focus a list without changing its
        # current row. Update the editor in that case as well.
        if event.type() == QEvent.Type.FocusIn:
            if watched is self.availableFilters:
                item = self.availableFilters.currentItem()
                if item is not None:
                    self._describe_available(item)
            elif watched is self.selectedFilters:
                self._describe_selected(self.selectedFilters.currentItem())
        target = next((w for w in (self.availableFilters, self.selectedFilters)
                       if watched is w.viewport()), None)
        if target is not None and event.type() in (
                QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            source = event.source()
            if source not in (self.availableFilters, self.selectedFilters):
                event.ignore()
                return True
            if source is target is self.availableFilters:
                event.ignore()
                return True
            if event.type() == QEvent.Type.Drop:
                rows = sorted(source.row(item) for item in source.selectedItems())
                if not rows:
                    event.ignore()
                    return True
                if target is self.selectedFilters:
                    pos = event.position().toPoint()
                    item = target.itemAt(pos)
                    index = target.row(item) if item else len(self.selected)
                    if item and pos.y() >= target.visualItemRect(item).center().y():
                        index += 1
                    if source is self.selectedFilters:
                        moving = [self.selected[i] for i in rows]
                        index -= sum(i < index for i in rows)
                        for i in reversed(rows):
                            self.selected.pop(i)
                    else:
                        moving = [source.item(i).text() for i in rows]
                    self.selected[index:index] = moving
                    self._refresh(index)
                else:
                    for i in reversed(rows):
                        self.selected.pop(i)
                    self._refresh(min(rows[0], len(self.selected) - 1)
                                  if self.selected else None)
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def filters(self):
        return ",".join(self.selected)

    def accept(self):
        # Reject accidental unescaped separators in a single filter's args.
        # This checks chain structure, not FFmpeg-specific option values.
        try:
            for token in self.selected:
                if len(split_filters(token)) != 1:
                    raise ValueError(f"Unescaped comma in filter parameters: {token}")
        except ValueError as exc:
            QMessageBox.warning(self, "Filter Builder", str(exc))
            return
        super().accept()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", choices=["audio", "video"])
    parser.add_argument("--current", default="")
    parser.add_argument("--db", type=Path)
    parser.add_argument("--ui", type=Path)
    parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable for filter help")
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    try:
        dialog = FilterBuilder(args.media, args.current,
                               db_path=args.db, ui_path=args.ui, ffmpeg=args.ffmpeg)
    except Exception as exc:
        QMessageBox.critical(None, "Filter Builder", str(exc))
        return 1
    if dialog.exec() == QDialog.DialogCode.Accepted:
        print(dialog.filters())
    else:
        print("Cancelled; original filters unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
