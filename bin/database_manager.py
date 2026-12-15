"""FreeFactory database management (GPLv3)."""
import os
import sqlite3
import subprocess
import codecs
from contextlib import closing
from pathlib import Path
from PyQt6.QtCore import QProcess, QProcessEnvironment, Qt
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QPlainTextEdit, QLabel,
                             QPushButton, QMessageBox)
from ffmpeg_db import DATABASE

SCRIPT = Path(__file__).resolve().parent / 'rebuilddb.sh'
TABLES = set('codecs encoders filters muxers bitstream_filters pixel_formats ffmpeg_build_info encoder_capabilities encoder_options encoder_option_values muxers_info muxer_options muxer_option_values filter_options filter_option_values bsf_options bsf_option_values global_options global_option_values muxer_compatibility encoder_option_provenance'.split())


def database_status(ffmpeg):
    try:
        output = subprocess.run([ffmpeg, '-version'], capture_output=True, text=True,
                                check=True, timeout=10, env={**os.environ, 'LC_ALL': 'C'}).stdout
        version = output.splitlines()[0].removeprefix('ffmpeg version ').split()[0]
    except (OSError, subprocess.SubprocessError, IndexError) as exc:
        return 'unavailable', 'FFmpeg unavailable', str(exc)
    try:
        with closing(sqlite3.connect(DATABASE.resolve().as_uri() + '?mode=ro', uri=True, timeout=2)) as db:
            if db.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise ValueError('SQLite quick_check failed')
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not TABLES <= tables:
                raise ValueError('Incomplete database schema')
            row = db.execute('SELECT build_output, built_at FROM ffmpeg_build_info WHERE id=1').fetchone()
            if not row:
                raise ValueError('Missing build information')
            for table in TABLES - {'encoder_option_provenance'}:
                if not db.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone():
                    raise ValueError(f'Empty table: {table}')
    except (sqlite3.Error, ValueError) as exc:
        return 'required', f'FFmpeg {version} — Rebuild required', str(exc)
    if row[0].strip() != output.strip():
        return 'recommended', f'FFmpeg {version} — Rebuild recommended', 'FFmpeg build differs from database. Built: ' + row[1]
    return 'current', f'FFmpeg {version} — Current', 'Database built: ' + row[1]


class RebuildDialog(QDialog):
    def __init__(self, ffmpeg, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Rebuild FFmpeg Database')
        self.resize(760, 480)
        self.running = True
        self.success = False
        self.decoder = codecs.getincrementaldecoder('utf-8')(errors='replace')
        layout = QVBoxLayout(self)
        self.status = QLabel('Rebuilding database. Please wait…')
        layout.addWidget(self.status)
        self.output = QPlainTextEdit(readOnly=True)
        layout.addWidget(self.output)
        self.done = QPushButton('Close')
        self.done.setEnabled(False)
        self.done.clicked.connect(self.accept)
        layout.addWidget(self.done)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        env = QProcessEnvironment.systemEnvironment()
        for key in ('SCRIPT_DIR', 'PYTHON', 'LOG_DIR', 'DB', 'FFMPEG'):
            env.remove(key)
        env.insert('DB', str(DATABASE))
        env.insert('LOG_DIR', str(DATABASE.parent / 'logs'))
        env.insert('FFMPEG', ffmpeg)
        env.insert('LC_ALL', 'C')
        self.process.setProcessEnvironment(env)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.error)
        self.process.start('/bin/bash', [str(SCRIPT)])

    def read_output(self):
        text = self.decoder.decode(bytes(self.process.readAllStandardOutput()))
        self.output.moveCursor(QTextCursor.MoveOperation.End)
        self.output.insertPlainText(text)
        self.output.ensureCursorVisible()

    def finished(self, code, status):
        self.read_output()
        self.output.insertPlainText(self.decoder.decode(b'', final=True))
        self.success = code == 0 and status == QProcess.ExitStatus.NormalExit
        self.complete('Database rebuild completed.' if self.success else f'Rebuild failed (exit {code}). See output above.')

    def error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.complete(self.process.errorString())

    def complete(self, message):
        self.running = False
        self.status.setText(message)
        self.done.setEnabled(True)

    def reject(self):
        if not self.running:
            super().reject()

    def closeEvent(self, event):
        if self.running:
            event.ignore()
        else:
            super().closeEvent(event)


class DatabaseManager:
    def __init__(self, window):
        self.window = window

    def ffmpeg(self):
        path = (self.window.config.get("PathtoFFmpegGlobal") or "").strip()
        if not path:
            return "ffmpeg"
        if Path(path).is_dir():
            return str(Path(path) / "ffmpeg")
        return path

    def refresh(self):
        state, message, detail = database_status(self.ffmpeg())
        label = getattr(self.window, 'labelDatabaseStatus', None)
        if label is not None:
            label.setText(message)
            label.setToolTip(detail)
            label.setStyleSheet('color: ' + {'current':'#218739', 'recommended':'#b87500', 'required':'#c83c3c', 'unavailable':'#c83c3c'}[state])
        return state, message, detail

    def wire(self):
        for name, handler in [('buttonRebuildDatabase', self.manual_rebuild), ('buttonViewRebuildLog', self.view_log)]:
            widget = getattr(self.window, name, None)
            if widget is not None:
                widget.clicked.connect(handler)
        self.refresh()

    def ensure_database(self):
        state, message, detail = self.refresh()
        if state == 'unavailable':
            QMessageBox.critical(self.window, 'FFmpeg unavailable', message + '\n' + detail)
            return False
        if state != 'required':
            return True
        QMessageBox.information(self.window, 'Database required', 'FreeFactory needs a valid FFmpeg database before startup. A rebuild will now run.')
        return self.rebuild()

    def rebuild(self):
        directory = DATABASE.parent
        if not directory.is_dir() or not os.access(directory, os.W_OK | os.X_OK):
            QMessageBox.warning(self.window, 'Database permissions', f'Cannot write to {directory}. Check freefactory group membership and log in again after any membership change.')
            return False
        logs = directory / 'logs'
        lock = Path(str(DATABASE) + '.rebuild.lock')
        if (logs.exists() and not os.access(logs, os.W_OK | os.X_OK)) or (lock.exists() and not os.access(lock, os.W_OK)):
            QMessageBox.warning(self.window, 'Database permissions', 'The rebuild log directory or lock file is not writable.')
            return False
        if not SCRIPT.is_file():
            QMessageBox.critical(self.window, 'Missing rebuild script', str(SCRIPT))
            return False
        dialog = RebuildDialog(self.ffmpeg(), self.window)
        dialog.exec()
        state, _, _ = self.refresh()
        return dialog.success and state == 'current'

    def manual_rebuild(self):
        if QMessageBox.question(self.window, 'Rebuild database?', 'Rebuild the shared FFmpeg database using the saved FFmpeg configuration?') != QMessageBox.StandardButton.Yes:
            return
        if self.rebuild():
            for combo, refresh in [(self.window.VideoPreset, self.window._refresh_video_presets), (self.window.VideoProfile, self.window._refresh_video_profiles)]:
                value = combo.currentData()
                text = combo.currentText()
                blocked = combo.blockSignals(True)
                refresh()
                combo.blockSignals(True)
                if text:
                    index = combo.findData(value) if value is not None else combo.findText(text)
                    if index < 0:
                        combo.addItem(text, value if value is not None else text)
                        index = combo.count() - 1
                    combo.setCurrentIndex(index)
                combo.blockSignals(blocked)

    def view_log(self):
        try:
            path = max((DATABASE.parent / 'logs').glob('rebuild-*.log'), key=lambda p: p.stat().st_mtime_ns)
            content = path.read_text(errors='replace')
        except (OSError, ValueError) as exc:
            QMessageBox.information(self.window, 'Rebuild log', f'No readable rebuild log: {exc}')
            return
        dialog = QDialog(self.window)
        dialog.setWindowTitle(path.name)
        dialog.resize(760, 480)
        layout = QVBoxLayout(dialog)
        output = QPlainTextEdit(readOnly=True)
        output.setPlainText(content)
        layout.addWidget(output)
        button = QPushButton('Close')
        button.clicked.connect(dialog.accept)
        layout.addWidget(button)
        dialog.exec()
