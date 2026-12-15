#!/usr/bin/env python3
"""Reusable FreeFactory flag editor; standalone CLI for testing."""
import argparse
import re
import sys
from pathlib import Path

from PyQt6 import uic
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import QApplication, QDialog, QListWidgetItem, QMessageBox
from ffmpeg_db import get_flag_choices

ROLE = Qt.ItemDataRole.UserRole
TOKEN = re.compile(r'[+-]?[A-Za-z0-9_]+')


def split_flags(text):
    """Preserve unfamiliar expressions as one opaque item, never discard them."""
    parts = TOKEN.findall(text)
    if ''.join(parts) != text or any(not p.startswith(('+', '-')) for p in parts[1:]):
        return [text] if text else []
    return parts


class FlagBuilder(QDialog):
    def __init__(self, category, current='', parent=None, *, encoder=None,
                 muxer=None, db_path=None, ui_path=None):
        super().__init__(parent)
        uic.loadUi(str(ui_path or Path(__file__).resolve().with_name('FlagsEditor.ui')), self)
        self.setWindowTitle(f'Flag Builder — {category}')
        self.choices = get_flag_choices(category, encoder=encoder, muxer=muxer, db_path=db_path)
        self.original = current
        self.selected = split_flags(current)
        for widget in (self.availableFlags, self.selectedFlags):
            # We own the move; report CopyAction to prevent Qt deleting rows again.
            widget.viewport().installEventFilter(self)
            widget.currentItemChanged.connect(self._describe)
            widget.itemDoubleClicked.connect(lambda item, w=widget: self._double_click(w, item))
        self.buttonClearAll.clicked.connect(self._clear)
        self._refresh()

    def _refresh(self):
        self.availableFlags.clear()
        self.selectedFlags.clear()
        used = {p.lstrip('+-') for p in self.selected}
        for name in self.choices:
            if name not in used:
                self.availableFlags.addItem(name)
        for token in self.selected:
            item = QListWidgetItem(token)
            self.selectedFlags.addItem(item)
        self.flagsPreview.setText(''.join(self.selected))
        self.flagDescription.clear()

    def _describe(self, item, previous):
        name = item.text().lstrip('+-') if item else ''
        description = self.choices.get(name, 'Existing manual flag or expression' if name else '')
        self.flagDescription.setText(description)
        self.flagDescription.setToolTip(description)

    def _clear(self):
        self.selected.clear()
        self._refresh()

    def _double_click(self, widget, item):
        if widget is self.availableFlags:
            self.selected.append('+' + item.text())
        else:
            self.selected.pop(widget.row(item))
        self._refresh()

    def eventFilter(self, watched, event):
        target = next((w for w in (self.availableFlags, self.selectedFlags)
                       if watched is w.viewport()), None)
        if target is not None and event.type() in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            source = event.source()
            if source not in (self.availableFlags, self.selectedFlags):
                event.ignore()
                return True
            if source is target is self.availableFlags:
                event.ignore()
                return True
            if event.type() == QEvent.Type.Drop:
                rows = sorted(source.row(item) for item in source.selectedItems())
                if target is self.selectedFlags:
                    pos = event.position().toPoint()
                    item = target.itemAt(pos)
                    index = target.row(item) if item else len(self.selected)
                    if item and pos.y() >= target.visualItemRect(item).center().y():
                        index += 1
                    if source is self.selectedFlags:
                        moving = [self.selected[i] for i in rows]
                        index -= sum(i < index for i in rows)
                        for i in reversed(rows):
                            self.selected.pop(i)
                    else:
                        moving = ['+' + source.item(i).text() for i in rows]
                    self.selected[index:index] = moving
                else:
                    for i in reversed(rows):
                        self.selected.pop(i)
                self._refresh()
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def flags(self):
        return ''.join(self.selected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('category', choices=['flags', 'flags2', 'fflags', 'movflags', 'mpv_flags'])
    parser.add_argument('--current', default='')
    parser.add_argument('--encoder')
    parser.add_argument('--muxer')
    parser.add_argument('--db', type=Path)
    parser.add_argument('--ui', type=Path)
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    try:
        dialog = FlagBuilder(args.category, args.current, encoder=args.encoder,
                             muxer=args.muxer, db_path=args.db, ui_path=args.ui)
    except Exception as exc:
        QMessageBox.critical(None, 'Flag Builder', str(exc))
        return 1
    if dialog.exec() == QDialog.DialogCode.Accepted:
        print(dialog.flags())
    else:
        print('Cancelled; original flags unchanged.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
