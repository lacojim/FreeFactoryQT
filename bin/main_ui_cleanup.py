#!/usr/bin/python3
# main.py (Phase 2 Refactor: Grouping + Cleanup)

#############################################################################
#               This code is licensed under the GPLv3
#    The following terms apply to all files associated with the software
#    unless explicitly disclaimed in individual files or parts of files.
#
#                           Free Factory
#
#                       Copyright 2013-2026
#                               by
#                     Jim Hines and Karl Swisher 
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#    You should have received a copy of the GNU General Public License
#    along with this program.  If not, see <http://www.gnu.org/licenses/>.
#############################################################################

# ============================
#         Imports
# ============================
import sys
import os
import shlex
import shutil
import subprocess
import atexit
import time
import argparse
from html import escape

from pathlib import Path
from datetime import datetime

from PyQt6.QtCore import Qt, QThread, QTimer, QUrl, QProcess, QDir, PYQT_VERSION_STR
from PyQt6.QtGui import QPixmap, QDesktopServices, QPalette, QColor, QIntValidator
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QListWidgetItem, QMessageBox,
    QTableWidgetItem, QDialog, QVBoxLayout, QPlainTextEdit,
    QPushButton, QFileDialog, QHeaderView, QLabel, QComboBox,
    QLineEdit, QMenu, QCheckBox, QTextEdit, QTextBrowser, QLCDNumber,
    QFormLayout, QDialogButtonBox, QTabWidget, QInputDialog
)
from PyQt6 import QtCore
from PyQt6.uic import loadUi
from PyQt6 import uic

from config_manager import ConfigManager
from factory_operations import list_factories_by_type, run_factory
from core import FFmpegWorker, FreeFactoryCore, FFmpegWorkerZone
from droptextedit import DropTextEdit
from ffmpeghelp import FFmpegHelpDialog
from version import get_version

from ffstreaming import StreamWorker, stop_all_streams

from ffnotifyservice import (
    connect_notify_service_controls,
    update_notify_service_mode_display,
    show_notify_service_menu
)
from importexport import ExportFactoryDialog, export_factory_logic, backup_factories_zip

from ffpresets import get_presets_for
from ffprofiles import get_profiles_for
from database_manager import DatabaseManager
from flag_builder import FlagBuilder
from filter_builder import FilterBuilder, split_filters


# Absolute path to the real script location, even when launched via a symlink
# This allows FreeFactory to launch from say /usr/local/bin/FreeFactory symlink
APP_DIR = Path(__file__).resolve().parent          # /opt/FreeFactory/bin
ROOT_DIR = APP_DIR.parent                          # /opt/FreeFactory (if you need it)


# This allows running from /usr/bin or /usr/local/bin
def asset(*parts: str) -> Path:
    """
    Build an absolute path to an app asset (.ui, icons, etc.).
    Tries APP_DIR first, then ROOT_DIR for convenience.
    """
    p = APP_DIR.joinpath(*parts)
    if not p.exists():
        q = ROOT_DIR.joinpath(*parts)
        if q.exists():
            return q
    return p  # return even if missing so you get a clear error



STATUS_COL = 5

######################################
# Add the Option to specify a .ui file
######################################
parser = argparse.ArgumentParser()
parser.add_argument(
    "-u", "-ui", "--ui",
    default=None,
    help="Specify alternate UI file"
)

args = parser.parse_args()


# --- Internal Factory-lock widget lists (module-level constants) ---
INTERNAL_FACTORY_WIDGETS = [
    "dropZone",
    "clearDropZoneButton",
]

# --- copy-lock widget lists (module-level constants) ---
VIDEO_COPY_WIDGETS = [
    "VideoSize",
    "VideoPixFormat",
    "VideoProfile",
    "VideoProfileLevel",
    "VideoTags",
    "VideoBitrate",
    "VideoFrameRate",
    "VideoAspect",
    "VideoPreset",
    "VideoBFrames",
    "VideoGroupPicSize",
    "FrameStrategy",
    "VideoFormat",
    "checkRemoveA53cc",
    "VideoCRF",
    #Advanced Video Options
    "ColorSpace",
    "ColorRange",
    "ColorTRC",
    "ColorSampleLocation",
    "ColorPrimaries",
    "checkAlternateScan",
    "checkNonLinearQuant",
    "SignalStandard",
    "SeqDispExt",
    "FieldOrder",
    "checkIntraVLC",
    "lineEdit_DC",
    "lineEdit_Qmin",
    "lineEdit_Qmax",
    "RcInitOccupancy",
    "BufSize",
    "checkGopTimecode",
]

AUDIO_COPY_WIDGETS = [
    "AudioExtension",   
    "AudioBitrate",
    "AudioSampleRate",
    "AudioTags",
    "AudioChannels",
    "AudioDitherMethod",
]
# ---------------------------------------------------------------------------
# LOCKED_COMBOS
#
# List of QComboBox widget objectNames that should be made
# "editable-but-readonly". This trick makes them behave as if they
# are editable (so they reset cleanly to a blank/default value when
# clearing or deleting a factory) while preventing the user from typing 
# arbitrary values or adding new items.
#
# Why:
# - Non-editable QComboBoxes don’t reset to blank easily.
# - Editable QComboBoxes do, but normally allow free text input.
# - By setting them editable and then locking their lineEdit to
#   read-only, we get the best of both worlds:
#     • Clean reset behavior
#     • No unwanted user input
#
# To add a new combo in the future, just include its objectName here.
# ---------------------------------------------------------------------------
LOCKED_COMBOS = [
    "VideoFormat",
    "FrameStrategy",
    "ColorPrimaries",
    "ColorTRC",
    "ColorSpace",
    "ColorRange",
    "ColorSampleLocation",
    "SignalStandard",
    "SeqDispExt",
    "FieldOrder",
    # Streaming/Record tab
    "streamInputProfile",
    "RecordAudioSource",
]



# ============================
#      Dialog Definitions
# ============================
class LicenseDialog(QDialog):
    def __init__(self, license_text, parent=None):
        super().__init__(parent)
        self.setWindowTitle("FreeFactory License")
        self.setMinimumSize(600, 400)
        layout = QVBoxLayout()

        logo_label = QLabel()
        logo_path = Path(__file__).parent.parent / "Pics" / "gplv3-88x31.png"
        if logo_path.exists():
            pixmap = QPixmap(str(logo_path))
            logo_label.setPixmap(pixmap)
            logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(logo_label)

        text_edit = QPlainTextEdit()
        text_edit.setReadOnly(True)
        text_edit.setPlainText(license_text)
        layout.addWidget(text_edit)

        close_btn = QPushButton("Close", self)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

        self.setLayout(layout)


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About FreeFactory")
        self.setMinimumSize(335, 235)
        layout = QVBoxLayout()

        logo_label = QLabel()
        logo_path = Path(__file__).parent.parent / "Pics" / "FreeFactoryProgramLogo.png"
        if logo_path.exists():
            pixmap = QPixmap(str(logo_path)).scaled(
                128, 128,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            logo_label.setPixmap(pixmap)
            logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(logo_label)

        about_text = f"""
        <b>FreeFactory</b><br>
        Version {get_version()}<br>
        An open-source professional media<br>conversion frontend for FFmpeg.<br><br>
        © 2013–2026 James Hines and Karl Swisher<br>
        Licensed under <a href='https://www.gnu.org/licenses/gpl-3.0.html'>GPLv3</a><br>
        <a href='https://github.com/lacojim/FreeFactoryQT'>github.com/lacojim/FreeFactoryQT</a>
        """
        text_label = QLabel(about_text)
        text_label.setOpenExternalLinks(True)
        text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(text_label)

        close_btn = QPushButton("Close", self)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.setLayout(layout)
        
# ============================
#     Main Application Stub
# ============================
class InternalFactoryWorker(QThread):
    result = QtCore.pyqtSignal(int, str)

    def __init__(self, name, directory, parent=None):
        super().__init__(parent)
        self.name = name
        self.directory = directory

    def run(self):
        try:
            rc = run_factory(
                self.name,
                factory_dir=self.directory,
                cancel_requested=self.isInterruptionRequested
            )
            self.result.emit(rc, "")
        except Exception as exc:
            self.result.emit(-1, str(exc))


class FreeFactoryApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = ConfigManager()
        self.core = FreeFactoryCore(self.config)
        self.factory_dirty = False
        self.active_threads = []
        self.queue_paused = False
        self._loaded_factory_name = None
        self._loaded_factory_internal = False
        self._internal_worker = None
        self._internal_live = None
        self._queue_active = False
        self._queue_worker_busy = False
        self.active_streams = {}
        self.active_streams_by_row = {}   # row_uid -> worker
        self._stream_row_seq = 0          # monotonic uid for stream rows
        self._is_closing = False          # Prevents noisey exiting
        self._is_stopping_recording = False



        ## Load UI File and CHECK for PyQt Version ##
        base_dir = Path(__file__).resolve().parent

        normal_ui = base_dir / "FreeFactory-tabs.ui"
        compat_ui = base_dir / "FreeFactory-tabs-compat.ui"

        detected_pyqt_version = PYQT_VERSION_STR

        # !!! TEST ONLY. DO NOT LEAVE UNCOMMENTED EXCEPT TO TEST !!!
        #detected_pyqt_version = "6.6.1"

        major, minor, *_ = detected_pyqt_version.split(".")
        pyqt_version = (int(major), int(minor))

        if args.ui:
            ui_path = base_dir / args.ui
        elif pyqt_version <= (6, 6) and compat_ui.exists():
            ui_path = compat_ui
        else:
            ui_path = normal_ui

        if not ui_path.exists():
            print(f"UI file not found: {ui_path}")
            sys.exit(1)

        print(f"Loading UI file: {ui_path}")
        print(f"PyQt Version: {detected_pyqt_version}")

        uic.loadUi(str(ui_path), self)




        # Apply combo lock behavior right after loading UI
        self._lock_combos()

        self.database_manager = DatabaseManager(self)
        if not self.database_manager.ensure_database():
            raise SystemExit(1)

        # ============================
        #     Setup UI
        # ============================
        self.setup_ui()
        self.database_manager.wire()
        self.populate_factory_list()
        self.setWindowTitle(f"FreeFactoryQt - {get_version()}")

        # Populate DefaultFactoryGlobal combo box with available factories
        factory_dir = self.config.get("FactoryLocation") or "/opt/FreeFactory/Factories"
        factory_paths = sorted(Path(factory_dir).glob("*"))
        factory_names = [f.name for f in factory_paths if f.is_file()] # Changed f.stem to f.name to fix factory files with a dot inside the name.
        self.DefaultFactoryGlobal.clear()
        # Add a blank space above Default Factory so it can be nulled. Also prevents first factory in list from being auto-selected by mistake.
        blank_text = ""
        self.DefaultFactoryGlobal.addItem(blank_text, None)                
        self.DefaultFactoryGlobal.addItems(factory_names)
        self.DefaultFactoryGlobal.setCurrentText(self.config.get("DefaultFactory", "default"))

        # Set Global Settings tab with config values
        self.CompanyNameGlobal.setText(self.config.get("CompanyNameGlobal"))
        self.CpuMaxConcurrentJobsGlobal.setValue(int(self.config.get("MaxConcurrentJobsCPU", "1") or 1))
        self.GpuMaxConcurrentJobsGlobal.setValue(int(self.config.get("MaxConcurrentJobsGPU", "2") or 2))
        self.MaxConcurrentJobsGlobal.setValue(int(self.config.get("MaxConcurrentJobs", "0") or 0))

        self.AppleDelaySecondsGlobal.setText(self.config.get("AppleDelaySeconds"))
        self.PathtoFFmpegGlobal.setText(self.config.get("PathtoFFmpegGlobal"))
        self.PathtoFactoriesGlobal.setText(self.config.get("FactoryLocation"))
        self.DefaultFactoryGlobal.setCurrentText(self.config.get("DefaultFactory"))
        self.DefaultOutputPath.setText(self.config.get("DefaultOutputPath"))

        # Auto-select and load the default factory
        default_factory = self.config.get("DefaultFactory")
        if default_factory:
            matching_items = self.listFactoryFiles.findItems(default_factory, Qt.MatchFlag.MatchExactly)
            if matching_items:
                self.listFactoryFiles.setCurrentItem(matching_items[0])
                self.load_selected_factory(matching_items[0])
                
        # after loading factories & building tabs
        if hasattr(self, "_wire_stream_tab_minimal"):
            self._wire_stream_tab_minimal()

    ## Method to Detect which UI file to load based on PyQt version ##
    def select_default_ui_file():
        base_dir = Path(__file__).resolve().parent

        normal_ui = base_dir / "FreeFactory-tabs.ui"
        compat_ui = base_dir / "FreeFactory-tabs-compat.ui"

        major, minor, *_ = PYQT_VERSION_STR.split(".")
        pyqt_version = (int(major), int(minor))

        print(f"PyQt Version: {PYQT_VERSION_STR}")

        if pyqt_version <= (6, 6) and compat_ui.exists():
            print(f"Using compatibility UI file: {compat_ui}")
            return compat_ui

        print(f"Using standard UI file: {normal_ui}")
        return normal_ui


    # =============================
    #       UI Setup and Menu Logic
    # =============================
    def setup_ui(self):
        self.SaveFFConfigGlobal.clicked.connect(self.save_global_config)
        self.toolButton_FactoriesPath.clicked.connect(self.select_factories_directory)
        self.toolButton_Default_Output_Path.clicked.connect(self.select_default_output_path)
        self.LoadFactoryTools.clicked.connect(self.launch_factory_tools)
      
        #self.ViewLicense.clicked.connect(self.show_license)        # Removed the Widget
        #self.AboutFreeFactory.clicked.connect(self.show_about)     # Removed the Widget
        self.toolButton_outputDir.clicked.connect(self.select_output_directory)
        self.toolButton_notifyDir.clicked.connect(self.select_notify_directory)
        self.PreviewCommand.clicked.connect(self.on_generate_command)
        self.RunInternalFactory.clicked.connect(self.run_internal_factory)
        self.buttonStopInternal.clicked.connect(self.stop_internal_factory)
        self._update_internal_factory_state()
       
        # FreeFactory Factory Management Buttons
        self.SaveFactory.clicked.connect(self.save_current_factory)
        self.DeleteFactory.clicked.connect(self.delete_current_factory)
        self.NewFactory.clicked.connect(self.new_factory)
        
        # Factory List
        self.listFactoryFiles.itemClicked.connect(self.load_selected_factory)   # For Mouse clicks
        self.listFactoryFiles.itemActivated.connect(self.load_selected_factory) # For Keyboard cursor and Enter

        # Filter the Factory list by the selected user-defined FACTORYTYPE.
        self.checkFilterByType.toggled.connect(self.populate_factory_list)
        self.FactoryType.activated.connect(self._on_factory_type_filter_activated)
        
        # File Queue Buttons
        self.startQueueButton.clicked.connect(self.start_conversion_queue)
        self.pauseQueueButton.clicked.connect(self.pause_or_resume_queue)
        self.clearQueueButton.clicked.connect(self.clear_conversion_queue)
        self.removeFromQueueButton.clicked.connect(self.remove_selected_from_queue)
        self.conversionQueueTable.setColumnWidth(0, 300)  # Input file
        self.conversionQueueTable.setColumnWidth(1, 300)  # Output file
        self.conversionQueueTable.setColumnWidth(2, 120)  # Status column
        self.conversionQueueTable.horizontalHeader().setStretchLastSection(True)
        
        # Streaming Buttons
        self.StartAllStreams.clicked.connect(self.start_all_streams)
        self.StopAllStreams.clicked.connect(self.stop_all_streams)
        self.StartStream.clicked.connect(self.start_selected_stream)
        self.StopStream.clicked.connect(self.stop_selected_stream)
        self.AddNewStream.clicked.connect(self.add_stream_to_table)
        self.RemoveStream.clicked.connect(self.remove_selected_stream)
        
        if hasattr(self, "AddVideoStreamFile"):
            self.AddVideoStreamFile.clicked.connect(self._on_add_video_stream_file)
        if hasattr(self, "AddAudioStreamFile"):
            self.AddAudioStreamFile.clicked.connect(self._on_add_audio_stream_file)
        
        # Populate Streaming Factory list
        factory_dir = self.config.get("FactoryLocation") or "/opt/FreeFactory/Factories"
        factory_files = sorted(Path(factory_dir).glob("*"))
        
        self.streamTable.setColumnWidth(0, 250)  # Input file
        self.streamTable.setColumnWidth(1, 250)  # Output file
        self.streamTable.setColumnWidth(2, 200)  # Input Audio column
        self.streamTable.setColumnWidth(3, 100)
        self.streamTable.setColumnWidth(4, 100)
        self.streamTable.horizontalHeader().setStretchLastSection(True)

        # Streaming Factories List
        factory_files = sorted(Path(factory_dir).glob("*"))
        factory_names = [f.name for f in factory_files if f.is_file()]
        self.streamFactorySelect.clear()
        self.streamFactorySelect.addItems(factory_names)
        
        # Recording Widgets Support
        # --- Recording UI ---
        self.buttonRecordOutputFolder.clicked.connect(self._on_choose_record_output_folder)
        self.StartStopRecording.clicked.connect(self._on_toggle_recording)
        self._update_record_button()  # initialize label
        
        self._init_record_timer()
        self.RecordElapsed.setStyleSheet("color: red; font-weight: bold; background-color: black; font-size: 12pt;")
       
        
        # Set up the Menu Items
        self.actionNewFactory.triggered.connect(self.new_factory)
        self.actionSaveFactory.triggered.connect(self.save_current_factory)
        self.actionDeleteFactory.triggered.connect(self.delete_current_factory)
        self.actionExitProgram.triggered.connect(self.close)
        self.actionOpenFactoryTools.triggered.connect(self.launch_factory_tools)
        self.actionFreeFactory_Manual.triggered.connect(self.open_manual)
        self.actionAbout_QT.triggered.connect(QApplication.instance().aboutQt)
        self.actionAboutFFmpeg.triggered.connect(self.show_about_ffmpeg)
        self.actionAboutGPL.triggered.connect(self.show_license)
        self.actionAboutFreeFactory.triggered.connect(self.show_about_dialog_existing)
        self.actionAddFactorytoStreamTable.triggered.connect(self.add_stream_to_table)

 
        # ---- Simple, idempotent codec wiring ----
        for combo, handler in [
            (getattr(self, "VideoCodec", None), self._on_vcodec_changed),
            (getattr(self, "AudioCodec", None), self._on_acodec_changed),
        ]:
            if combo:
                try: combo.currentTextChanged.disconnect()
                except Exception: pass
                combo.currentTextChanged.connect(handler)

# --- Validators for numeric-only QLineEdits (DC, QMIN, QMAX) ---
        def _int_field(name: str, minv: int, maxv: int):
            w = getattr(self, name, None)
            if w is not None:
                w.setValidator(QIntValidator(minv, maxv, self))

        _int_field("lineEdit_DC",   -8, 16)      # -dc (FFmpeg default 0; allow negatives)
        _int_field("lineEdit_Qmin", -1, 69)      # -qmin (default 2; allow -1)
        _int_field("lineEdit_Qmax", -1, 1024)    # -qmax (default 31; allow big)

        # --- Live clamp (revert to last good) for DC/Qmin/Qmax ---
        def _install_live_clamp(name: str, minv: int, maxv: int):
            w = getattr(self, name, None)
            if not w:
                return

            last_good = {"text": ""}  # per-field stash

            def accept(text: str) -> bool:
                t = (text or "").strip()
                if t == "" or t == "-":
                    return True  # allow blank & in-progress negative sign
                # quick numeric check
                if t.startswith("-"):
                    digits = t[1:]
                else:
                    digits = t
                if not digits.isdigit():
                    return False
                try:
                    n = int(t)
                except ValueError:
                    return False
                return (minv <= n <= maxv)

            def on_text_edited(t: str):
                if accept(t):
                    last_good["text"] = t
                else:
                    # revert to last good
                    pos = w.cursorPosition()
                    w.blockSignals(True)
                    w.setText(last_good["text"])
                    w.blockSignals(False)
                    # try to keep cursor sensible
                    w.setCursorPosition(max(0, min(pos - 1, len(w.text()))))

            # initialize last_good with current contents
            last_good["text"] = (w.text() or "").strip()
            w.textEdited.connect(on_text_edited)

        # attach to intended bounds
        _install_live_clamp("lineEdit_DC",   -8, 16)
        _install_live_clamp("lineEdit_Qmin", -1, 69)
        _install_live_clamp("lineEdit_Qmax", -1, 1024)


    # =================================
    #       FFmpeg Help Buttons
    #     UI Setup Logic Continues
    # =================================
        self.helpVCodecsAll.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Video Codecs", ["-codecs"])
        )
        
        self.helpVCodecsFiltered.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog(
                f"Encoder Help: {self.helpVCodecsFilter.text()}",
                ["-h", f"encoder={self.helpVCodecsFilter.text()}"]
            )
        )

        self.helpACodecsAll.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Audio Codecs", ["-codecs"])
        )
        
        self.helpACodecsFiltered.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog(
                f"Encoder Help: {self.helpACodecsFilter.text()}",
                ["-h", f"encoder={self.helpACodecsFilter.text()}"]
            )
        )

        self.helpMuxersAll.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Muxers", ["-muxers"])
        )
        
        self.helpMuxersFiltered.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog(
                f"Muxer Help: {self.helpMuxersFilter.text()}",
                ["-h", f"muxer={self.helpMuxersFilter.text()}"]
            )
        )

        self.helpVFiltersAll.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Video Filters", ["-filters"])
        )

        self.helpVFiltersFiltered.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog(
                f"Video Filter Help: {self.helpVFiltersFilter.text()}",
                ["-h", f"filter={self.helpVFiltersFilter.text()}"]
            )
        )

        self.helpAFiltersAll.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Audio Filters", ["-filters"])
        )

        self.helpAFiltersFiltered.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog(
                f"Audio Filter Help: {self.helpAFiltersFilter.text()}",
                ["-h", f"filter={self.helpAFiltersFilter.text()}"]
            )
        )
            
        self.helpBSFAll.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Bitstream Filters", ["-bsfs"])
        )

        self.helpBSFFiltered.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog(
                f"Bitstream Filter Help: {self.helpBSFFilter.text()}",
                ["-h", f"bsf={self.helpBSFFilter.text()}"]
            )
        )            

        self.helpPixFormatsAll.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Pixel Formats", ["-pix_fmts"])
        )

        self.helpDevicesAll.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Devices", ["-devices"])
        )
        
        if hasattr(self, "buttonDecklinkInfo"):
            self.buttonDecklinkInfo.clicked.connect(self.show_decklink_info)

        self.helpAllHelp.clicked.connect(
            lambda: self.open_ffmpeg_help_dialog("Full FFmpeg Help", ["-h", "full"])
        )

        # FreeFactory DropZones 
        self.dropZone.filesDropped.connect(self.handle_dropped_files)
        self.queueDropZone.filesDropped.connect(self.handle_dropped_files_to_queue)
        
        if hasattr(self, "dropZoneFFplay"):
            self.dropZoneFFplay.filesDropped.connect(self.handle_dropped_files_ffplay)
        
        # FreeFactory Service Buttons
        update_notify_service_mode_display(self)
        connect_notify_service_controls(self)
        self.clearNotifyStatusButton.clicked.connect(lambda: self.listNotifyServiceStatus.clear())
        
        self.buttonAddNotifyDir.clicked.connect(self._add_notify_folder)
        self.RemoveNotifyFolders.clicked.connect(self._remove_notify_folder)

        # Populate on startup:
        for p in self.config.get_notify_folders():
            self.listNotifyFolders.addItem(p)

        # FreeFactory Clear Preview, Dropzone and Stream Logging Buttons        
        self.clearPreviewButton.clicked.connect(lambda: self.PreviewCommandLine.clear())
        self.clearDropZoneButton.clicked.connect(lambda: self.dropZone.clear())
        self.clearStreamLogButton.clicked.connect(lambda: self.streamLogOutput.clear())

        # Ghost MinMaxBitrate checkbox if VideoBitrate is empty (uses _update_minmax_lock_state method below)
        self.VideoBitrate.currentTextChanged.connect(self._update_minmax_lock_state)
        self.checkMatchMinMaxBitrate.toggled.connect(self._update_minmax_lock_state)
        self._update_minmax_lock_state()

        # Ghost ForceConstantFrameRate checkbox if Frame rate is empty (uses _update_minmax_lock_state method below)
        self.VideoFrameRate.currentTextChanged.connect(self._update_cfr_lock_state)
        self.checkForceCFR.toggled.connect(self._update_cfr_lock_state)
        self._update_cfr_lock_state()
        
        # Tooltips for Embedded Tabs
        self._wire_tab_tooltips()

        # --- inside FreeFactoryApp.setup_ui(), AFTER both combos exist ---
        self.VideoCodec.currentTextChanged.connect(self._refresh_video_presets)
        self._refresh_video_presets()  # initial populate from current codec
        self.VideoPreset.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
        
        # Video Profiles (similar to above)
        self.VideoCodec.currentTextChanged.connect(self._refresh_video_profiles)
        self._refresh_video_profiles()  # initial populate from current codec
        self.VideoProfile.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)

        # Add Support for Multiple Outputs
        assert hasattr(self, "checkMultiOutput"), "QCheckBox 'checkMultiOutput' not found"
        self.checkMultiOutput.toggled.connect(self.update_output_ui_state)
        self.update_output_ui_state()

        # Add Support for A/V Analysis
        self.checkAnalyzeAudio.toggled.connect(self._update_audio_analysis_state)
        self.AudioAnalysisType.currentTextChanged.connect(self._update_audio_analysis_state)
        self._update_audio_analysis_state()

        self.checkAnalyzeVideo.toggled.connect(self._update_video_analysis_state)
        self.VideoAnalysisType.currentTextChanged.connect(self._update_video_analysis_state)
        self._update_video_analysis_state()

        # Add Timecode widgets (under advanced video)
        self.TimeCodeMode.currentIndexChanged.connect(self._update_timecode_state)
        self.TimeCodeMode.currentIndexChanged.connect(self._fix_timecode_separator)
        self.TimeCodeStart.editingFinished.connect(self._fix_timecode_separator)

        self._update_timecode_state()

        # Add HTML support to Factory Summary
        # Initialize flags builders
        self._init_flags_builders()
        self._init_filter_builders()
        
        self.FactorySummary.setTextFormat(Qt.TextFormat.RichText)
        self.FactorySummary.setTextInteractionFlags(
            Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        self.FactorySummary.setOpenExternalLinks(False)
        self.FactorySummary.linkActivated.connect(
            self.navigate_factory_summary
        )        
        # We may remove this later but works well for now.
        self.labelTimingControlsLink.linkActivated.connect(self.navigate_factory_summary)
        
        
        
        
        
    # Add Timecode widgets intelligence (under advanced video) This makes sure you have the correct ";" or ":" for DF or NDF.
    def _update_timecode_state(self, *_):
        mode = self.TimeCodeMode.currentText().strip().upper()
        enabled = mode in ("DF", "NDF")

        self.TimeCodeStart.setEnabled(enabled)
        if hasattr(self, "l_TimeCodeStart"):
            self.l_TimeCodeStart.setEnabled(enabled)

        if not enabled:
            return

        if not self.TimeCodeStart.text().strip():
            self.TimeCodeStart.setText("00:00:00;00" if mode == "DF" else "00:00:00:00")

    def _fix_timecode_separator(self):
        mode = self.TimeCodeMode.currentText().strip().upper()
        if mode not in ("DF", "NDF"):
            return

        tc = self.TimeCodeStart.text().strip()
        if not tc:
            return

        sep = ";" if mode == "DF" else ":"

        # Only touch full-ish timecode strings.
        # Example: 00:00:00:00 or 00:00:00;00
        if len(tc) >= 11:
            fixed = tc[:-3] + sep + tc[-2:]
            if fixed != tc:
                self.TimeCodeStart.blockSignals(True)
                self.TimeCodeStart.setText(fixed)
                self.TimeCodeStart.blockSignals(False)
    # END Timecode widgets intelligence



    # category, builder button, collector, clear button, Factory key
    FLAG_BUILDERS = (
        ("flags", "buttonFlags", "FlagsCollector", "clearFlags", "FLAGS"),
        ("flags2", "buttonFlags2", "Flags2Collector", "clearFlags2", "FLAGS2"),
        ("fflags", "buttonFFlags", "FFlagsCollector", "clearFFlags", "FFLAGS"),
        ("movflags", "buttonMovFlags", "MovFlagsCollector", "clearMovFlags", "MOVFLAGS"),
        ("mpv_flags", "buttonMPVFlags", "MPVFlagsCollector", "clearMPVFlags", "MPVFLAGS"),
    )

    def _init_flags_builders(self):
        for category, button_name, collector_name, clear_name, _ in self.FLAG_BUILDERS:
            collector = self._w(collector_name)
            button = self._w(button_name)
            clear = self._w(clear_name)
            if collector is None:
                continue
            collector.setReadOnly(False)
            if button is not None:
                button.clicked.connect(
                    lambda checked=False, c=category, w=collector: self._open_flag_builder(c, w)
                )
            if clear is not None:
                clear.clicked.connect(collector.clear)

    def _open_flag_builder(self, category, collector):
        try:
            dialog = FlagBuilder(category, collector.text(), parent=self,
                                 ui_path=asset("FlagsEditor.ui"))
            if dialog.exec() == QDialog.DialogCode.Accepted:
                collector.setText(dialog.flags())
        except Exception as exc:
            QMessageBox.critical(self, "Flag Builder", str(exc))


    # media, builder button, collector, clear, presets combo, presets label, Factory key
    FILTER_BUILDERS = (
        ("video", "buttonVideoFilters", "VideoFiltersCollector", "clearVideoFilters",
         "videoFiltersPresetsCombo", "l_VideoFilterPresets", "VIDEOFILTERS"),
        ("audio", "buttonAudioFilters", "AudioFiltersCollector", "clearAudioFilters",
         "audioFiltersPresetsCombo", "l_AudioFilterPresets", "AUDIOFILTERS"),
    )

    def _filter_field_name(self, media):
        """Return the collector that owns this media type's Factory filter chain."""
        for kind, _, collector, _, _, _, _ in self.FILTER_BUILDERS:
            if kind == media:
                return collector
        raise ValueError(f"Unknown filter media type: {media}")

    def _reset_filter_preset(self, combo):
        if combo is None:
            return
        previous = combo.blockSignals(True)
        try:
            combo.setCurrentIndex(-1)
        finally:
            combo.blockSignals(previous)

    def _append_filter_preset(self, combo, collector, index):
        try:
            if index < 0 or index >= combo.count():
                return
            # Designer items currently contain raw filter chains. Support
            # friendly names with a chain in UserRole when presets evolve.
            data = combo.itemData(index)
            preset = data if isinstance(data, str) else combo.itemText(index)
            if not preset.strip():
                return
            current = collector.text()
            # Guard against accidental append to incomplete or complex graphs.
            split_filters(preset)
            if current.strip():
                split_filters(current)
                collector.setText(current + "," + preset)
            else:
                collector.setText(preset)
        except ValueError as exc:
            QMessageBox.warning(self, "Filter Presets", str(exc))
        finally:
            # A preset selector is a quick-insert tool, not a second editor.
            # Resetting also permits immediately selecting the same preset again.
            self._reset_filter_preset(combo)

    def _init_filter_builders(self):
        for media, button_name, collector_name, clear_name, preset_name, _, _ in self.FILTER_BUILDERS:
            collector = self._w(collector_name)
            button = self._w(button_name)
            clear = self._w(clear_name)
            presets = self._w(preset_name)
            if collector is None:
                continue
            collector.setReadOnly(False)
            if button is not None:
                button.clicked.connect(
                    lambda checked=False, m=media, w=collector: self._open_filter_builder(m, w)
                )
            if clear is not None:
                clear.clicked.connect(collector.clear)
            if presets is not None:
                presets.setEditable(False)
                self._reset_filter_preset(presets)
                presets.activated.connect(
                    lambda index, c=presets, w=collector: self._append_filter_preset(c, w, index)
                )

            codec = self._w("VideoCodec" if media == "video" else "AudioCodec")
            if codec is not None:
                self._apply_filter_copy_lock(
                    media, is_copy=self._is_copy_text(codec.currentText()),
                    clear_on_disable=False)

    def _open_filter_builder(self, media, collector):
        try:
            ffmpeg_path = (self.PathtoFFmpegGlobal.text() or "").strip() or "ffmpeg"
            if os.path.isdir(ffmpeg_path):
                ffmpeg_path = os.path.join(ffmpeg_path, "ffmpeg")
            ffmpeg_path = shutil.which(ffmpeg_path) or ffmpeg_path
            dialog = FilterBuilder(media, collector.text(), parent=self,
                                   ui_path=asset("FiltersEditor.ui"),
                                   ffmpeg=ffmpeg_path)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                collector.setText(dialog.filters())
        except Exception as exc:
            QMessageBox.critical(self, "Filter Builder", str(exc))


    # =================================
    #       End UI Setup Logic
    # =================================


    def _update_audio_analysis_state(self, *_):
        enabled = self.checkAnalyzeAudio.isChecked()
        
        self.AudioAnalysisType.setEnabled(enabled)
        if hasattr(self, "l_AudioAnalysisType"):
            self.l_AudioAnalysisType.setEnabled(enabled)

        # Show Audio Analysis Report checkbox
        if hasattr(self, "checkShowAudioAnalysisReport"):
            self.checkShowAudioAnalysisReport.setEnabled(enabled)
            if not enabled:
                self.checkShowAudioAnalysisReport.setChecked(False)
        # This checks the Report Box if VolumeDetect is selected, since VolumeDetect is a report only filter.
        analysis_type = self.AudioAnalysisType.currentText().strip().lower()

        if hasattr(self, "checkShowAudioAnalysisReport"):
            self.checkShowAudioAnalysisReport.setEnabled(enabled)

            if not enabled:
                self.checkShowAudioAnalysisReport.setChecked(False)

            elif analysis_type == "volumedetect":
                self.checkShowAudioAnalysisReport.setChecked(True)
                self.checkShowAudioAnalysisReport.setEnabled(False)


    def _update_video_analysis_state(self, *_):
        enabled = self.checkAnalyzeVideo.isChecked()
        
        self.VideoAnalysisType.setEnabled(enabled)
        if hasattr(self, "l_VideoAnalysisType"):
            self.l_VideoAnalysisType.setEnabled(enabled)

        # Show Video Analysis Report checkbox
        if hasattr(self, "checkShowVideoAnalysisReport"):
            self.checkShowVideoAnalysisReport.setEnabled(enabled)
            if not enabled:
                self.checkShowVideoAnalysisReport.setChecked(False)
            

        


    # Ghost single output widgets when Multi-Outputs is checked
    def update_output_ui_state(self, *_):
        multi = bool(self.checkMultiOutput.isChecked())

        # Widgets that only make sense when we're auto-creating ONE output file
        single_output_widgets = [
            "VideoWrapper",        # container/extension resolver
            "AudioExtension",  # audio-only extension
            "ForceFormat",         # -f <format> for single output
            "SubtitleCodecs",      # embedding into the single output
            "NotifyDirectory",
            "EncodeLength",
            "VideoStartTimeOffset",
            "VideoStartTimeOffsetInput",
            # add others that specifically feed the single auto-output file
        ]

        for name in single_output_widgets:
            w = self._w(name)
            lbl = self._lbl(name)
            if w is not None:
                self._set_enabled_pair(w, lbl, not multi)  # ghost when multi=True

        if multi:
            self.statusBar().showMessage(
                "Multi-Output enabled: specify output paths "
                "using {OUTDIR} and {STEM}, and control timing "
                "through Manual Options."
            )
        else:
            self.statusBar().clearMessage()
    
    # Read from factory → UI
    def _truthy(self, v) -> bool:
        return str(v).strip().lower() in {"1","true","yes","on"}

    def _read_factory_into_ui(self, fac: dict):
        ...
        self.checkMultiOutput.setChecked(self._truthy(fac.get("MULTIOUTPUT", "False")))
        self.update_output_ui_state()
    
    # Collect UI → factory
    def _collect_ui_to_factory(self) -> dict:
        fac = {}
        ...
        fac["MULTIOUTPUT"] = "True" if self.checkMultiOutput.isChecked() else "False"
        return fac


    # ===================================
    #     Stop All Streams and Conversions
    #         on Exit w/confirmation
    #               UI Only
    # ===================================
    def closeEvent(self, event):
        if self._internal_worker is not None or self._queue_active:
            QMessageBox.warning(self, "Conversion active", "Wait for the Internal Factory or batch queue to finish before exiting.")
            event.ignore()
            return
        if self._internal_live is not None:
            self.stop_internal_live()
            event.ignore()
            self.statusBar().showMessage("Live playback stopping; close again when stopped.")
            return
        self._is_closing = True

        # UI-managed activity only (does NOT touch FreeFactoryConversion.py processes)
        active_threads = list(getattr(self, "active_threads", []))
        has_threads = any(getattr(t, "isRunning", lambda: False)() for t, _ in active_threads)
        has_streams = bool(getattr(self, "active_streams_by_row", {}))

        if has_streams or has_threads:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle("Exit FreeFactory?")
            box.setText("You currently have active streams and/or conversions running.<br>Exiting will abort all (UI-managed only).")
            box.setInformativeText("Do you want to exit now?")
            box.setStandardButtons(QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ok)
            box.setDefaultButton(QMessageBox.StandardButton.Cancel)
            result = box.exec()
            if result == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return

            # Audit trail (UI-only shutdown)
            print("[FreeFactory] Exit requested — stopping UI-managed streams/conversions")

        # Stop UI-owned recording if running (independent of service)
        try:
            self._stop_recording_proc()   # <- idempotent, safe if already None/finished
        except Exception:
            pass


        # Stop UI-managed streams only
        try:
            # This should terminate only the ffmpeg processes spawned by the UI’s stream table workers
            self.stop_all_streams()
        except Exception:
            pass

        # Wind down UI conversion threads only
        try:
            for (thread, _worker) in active_threads:
                try:
                    thread.quit()
                    thread.wait(3000)
                except Exception:
                    pass
        except Exception:
            pass

        super().closeEvent(event)

# --- 2) Wiring / state orchestration ----------------------------------------        
    def _wire_stream_tab_minimal(self):
        """Call this once after UI is built and factories are loaded."""
        # Prevent duplicates if setup_ui() ever calls us twice
        if getattr(self, "_stream_tab_wired", False):
            self.update_stream_ui_state()
            return
        self._stream_tab_wired = True

        # React to StreamMgrMode changes
        mode = getattr(self, "StreamMgrMode", None)
        if mode and hasattr(mode, "currentTextChanged"):
            mode.currentTextChanged.connect(
                self.update_stream_ui_state,
                type=Qt.ConnectionType.UniqueConnection
            )

        # React to stream factory selector changes (QComboBox or QListWidget)
        sel = getattr(self, "streamFactorySelect", None)
        if sel:
            if hasattr(sel, "currentTextChanged"):      # QComboBox
                sel.currentTextChanged.connect(
                    self.update_stream_ui_state,
                    type=Qt.ConnectionType.UniqueConnection
                )
            elif hasattr(sel, "currentItemChanged"):    # QListWidget
                sel.currentItemChanged.connect(
                    self.update_stream_ui_state,
                    type=Qt.ConnectionType.UniqueConnection
                )

        # Initial pass so the UI reflects the current mode on load
        self.update_stream_ui_state()

    # ─────────────────────────────────────────────────────────────────────────────
    # Unified, authoritative state machine for Streaming/Recording UI
    # ─────────────────────────────────────────────────────────────────────────────

    def update_stream_ui_state(self, *_):
        """
        Single source of truth for mode-based ghosting:
        Modes:
            - Off             → stream: off, record: off, table: off (Stop/StopAll re-enabled)
            - Stream          → stream: on,  record: off, table: on
            - Record          → stream: off, record: on,  table: off (Stop/StopAll re-enabled)
            - Record+Stream   → stream: on,  record: on,  table: on
        Additional rules:
            - Always ghost/enabled labels with their widgets (l_<name>).
            - Do NOT clear values here (pure enable/disable).
            - StartStream is forcibly disabled only in Off mode.
            - StopStream / StopAllStreams remain clickable even when the table is ghosted.
        """
        mode = (self._get_stream_mode() or "Off").strip()

        # Decide group states
        if mode == "Stream":
            stream_enabled, record_enabled, table_enabled = True, False, True
        elif mode == "Record":
            stream_enabled, record_enabled, table_enabled = False, True, False
        elif mode in ("Record+Stream", "Stream+Record"):
            stream_enabled, record_enabled, table_enabled = True, True, True
        else:  # Off
            stream_enabled, record_enabled, table_enabled = False, False, False

        # Sweep groups
        self._ghost_group_by_names(self._stream_controls_names(), stream_enabled)
        self._ghost_group_by_names(self._record_controls_names(), record_enabled)
        self._ghost_group_by_names(self._stream_table_names(), table_enabled)

        # Special-case: Stop buttons must stay enabled even if the table group is ghosted.
        for stop_btn_name in ("StopStream", "StopAllStreams"):
            btn = getattr(self, stop_btn_name, None)
            if btn is not None:
                try:
                    btn.setEnabled(True)
                except Exception:
                    pass
            lbl = getattr(self, f"l_{stop_btn_name}", None)
            if lbl is not None:
                try:
                    lbl.setEnabled(True)
                except Exception:
                    pass

        # Special-case: StartStream is force-disabled in Off
        start_btn = getattr(self, "StartStream", None)
        if start_btn is not None:
            try:
                start_btn.setEnabled(mode != "Off")
            except Exception:
                pass

# --- 3) UI helpers (generic, widget-agnostic) --------------------------------

# Make certain QComboBoxes editable-but-readonly so they reset cleanly while preventing users from typing values.
# The list of locked combos is at the top of this file
    def _lock_combos(self):
        # Apply lock behavior to all combos listed in LOCKED_COMBOS.
        for name in LOCKED_COMBOS:
            cb = getattr(self, name, None)
            if cb is not None:
                cb.setEditable(True)
                cb.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
                cb.lineEdit().setReadOnly(True)


    # ============================
    #     Ghost Widgets when Copy
    #     Codec is selected Helpers
    # ============================

    def _w(self, name: str):
        return getattr(self, name, None)

    def _lbl(self, name: str):
        return getattr(self, f"l_{name}", None)

    def _set_enabled(self, obj, on: bool):
        if obj is not None:
            try: obj.setEnabled(on)
            except Exception: pass

    # Helper to clear widgets
    def _clear_value(self, w):
        if w is None:
            return
        # Only clear "safe" inputs; never destroy combo items.
        try:
            if isinstance(w, QCheckBox):
                w.setChecked(False)
                return
            if hasattr(w, "setText"):
                w.setText("")
                return
            if hasattr(w, "setPlainText"):
                w.setPlainText("")
                return
            if hasattr(w, "setValue"):
                # Reset to minimum if available, else 0
                v = w.minimum() if hasattr(w, "minimum") else 0
                w.setValue(v)
                return
            if hasattr(w, "isEditable") and hasattr(w, "setEditText") and w.isEditable():
                w.setEditText("")  # editable combo only
                return
        except Exception:
            pass

    def _iter_widgets_by_names(self, names):
        # Yield (name, widget, label_widget_or_None) for each existing name.
        for name in names:
            w = getattr(self, name, None)
            if w is None:
                continue
            lbl = getattr(self, f"l_{name}", None)
            yield name, w, lbl

    def _set_enabled_pair(self, w, lbl, enabled: bool):
        # Enable/disable a widget and its label (if present).
        try:
            w.setEnabled(enabled)
        except Exception:
            pass
        if lbl is not None:
            try:
                lbl.setEnabled(enabled)
            except Exception:
                pass

    def _ghost_group_by_names(self, names, enabled: bool):
        """Enable/disable an entire group of named widgets (plus their labels)."""
        for _, w, lbl in self._iter_widgets_by_names(names):
            self._set_enabled_pair(w, lbl, enabled)
            
    def _is_copy_text(self, s: str) -> bool:
        return (s or "").strip().lower() == "copy"
 
    # ============================
    #     End Ghost Widget Helpers
    # ============================
    

    # Set up the Dictionary for all Widgets and Factory keys
    def _combo_key_map(self) -> dict[str, str]:
        return {
            "FactoryType":              "FACTORYTYPE",              # QComboBox
            "FactoryDescription":       "FACTORYDESCRIPTION",       # QLineEdit
            "NotifyDirectory":          "NOTIFYDIRECTORY",          # QLineEdit
            "OutputDirectory":          "OUTPUTDIRECTORY",          # QLineEdit

            # Video
            "VideoCodec":               "VIDEOCODECS",              # QComboBox
            "VideoWrapper":             "VIDEOWRAPPER",             # QComboBox
            "VideoFrameRate":           "VIDEOFRAMERATE",           # QComboBox
            "checkForceCFR":            "FRAMERATECFR",             # QCheckBox
            "VideoSize":                "VIDEOSIZE",                # QComboBox
            self._filter_field_name("video"): "VIDEOFILTERS",        # QLineEdit
            "VideoPixFormat":           "VIDEOPIXFORMAT",           # QComboBox
            "VideoAspect":              "ASPECT",                   # QComboBox
            "VideoBitrate":             "VIDEOBITRATE",             # QComboBox
            "checkMatchMinMaxBitrate":  "MATCHMINMAXBITRATE",       # QCheckBox
            "VideoProfile":             "VIDEOPROFILE",             # QComboBox
            "VideoProfileLevel":        "VIDEOPROFILELEVEL",        # QComboBox
            "VideoPreset":              "VIDEOPRESET",              # QComboBox
            "VideoTags":                "VIDEOTAGS",                # QComboBox
            "VideoCRF":                 "VIDEOCRF",                 
            "VideoStreamID":            "VIDEOSTREAMID",            # QLineEdit
            "VideoGroupPicSize":        "GROUPPICSIZE",             # QLineEdit
            "VideoBFrames":             "BFRAMES",                  # QLineEdit
            "FrameStrategy":            "FRAMESTRATEGY",            # QComboBox
            "VideoFormat":              "VIDEOFORMAT",              # QComboBox
            "ForceFormat":              "FORCEFORMAT",              # QComboBox
            "EncodeLength":             "ENCODELENGTH",             # QLineEdit
            "VideoStartTimeOffset":     "STARTTIMEOFFSET",          # QLineEdit
            "VideoStartTimeOffsetInput": "STARTTIMEOFFSETINPUT",    # QLineEdit
            
            # Advanced Video Options
            "ColorSpace":               "COLORSPACE",               # QComboBox
            "ColorRange":               "COLORRANGE",               # QComboBox
            "ColorTRC":                 "COLORTRC",                 # QComboBox
            "ColorSampleLocation":      "COLORSAMPLELOCATION",      # QComboBox
            "ColorPrimaries":           "COLORPRIMARIES",           # QComboBox
            "checkAlternateScan":       "ALTERNATESCAN",            # QCheckBox
            "checkNonLinearQuant":      "NONLINEARQUANT",           # QCheckBox
            "SignalStandard":           "SIGNALSTANDARD",           # QComboBox
            "SeqDispExt":               "SEQDISPEXT",               # QComboBox
            "FieldOrder":               "FIELDORDER",               # QComboBox
            "checkIntraVLC":            "INTRAVLC",                 # QCheckBox
            "lineEdit_DC":              "DC",                       # QLineEdit
            "lineEdit_Qmin":            "QMIN",                     # QLineEdit
            "lineEdit_Qmax":            "QMAX",                     # QLineEdit
            "RcInitOccupancy":          "RCINITOCCUPANCY",          # QLineEdit
            "BufSize":                  "BUFSIZE",                  # QLineEdit
            "FlagsCollector":           "FLAGS",                    # QLineEdit
            "Flags2Collector":          "FLAGS2",                   # QLineEdit
            "FFlagsCollector":          "FFLAGS",                   # QLineEdit
            "MovFlagsCollector":        "MOVFLAGS",                 # QLineEdit
            "MPVFlagsCollector":        "MPVFLAGS",                 # QLineEdit
            "TimeCodeMode":             "TIMECODEMODE",             # QComboBox
            "TimeCodeStart":            "TIMECODESTART",            # QLineEdit
            "checkGopTimecode":         "TIMECODEGOP",              # QCheckBox

            # Subtitles
            "SubtitleCodecs":           "SUBTITLECODECS",           # QComboBox
            "checkRemoveA53cc":         "REMOVEA53CC",              # QCheckBox
            "SubtitleStreamID":         "SUBTITLESTREAMID",         # QLineEdit

            # Audio
            "AudioCodec":               "AUDIOCODECS",              # QComboBox
            "AudioBitrate":             "AUDIOBITRATE",             # QComboBox
            "AudioSampleRate":          "AUDIOSAMPLERATE",          # QComboBox
            "AudioTags":                "AUDIOTAGS",                # QComboBox
            "AudioExtension":           "AUDIOFILEEXTENSION",       # QComboBox
            self._filter_field_name("audio"): "AUDIOFILTERS",        # QLineEdit
            "AudioChannels":            "AUDIOCHANNELS",            # QComboBox
            "AudioStreamID":            "AUDIOSTREAMID",            # QLineEdit
            #"AudioDitherMethod":        "AUDIODITHERMETHOD",        # QComboBox

            # A/V Analysis
            "checkAnalyzeAudio":        "ANALYZEAUDIO",             # QCheckBox
            "checkAnalyzeVideo":        "ANALYZEVIDEO",             # QCheckBox
            "AudioAnalysisType":        "AUDIOANALYSISTYPE",        # QComboBox
            "VideoAnalysisType":        "VIDEOANALYSISTYPE",        # QComboBox
            #"checkShowAudioAnalysisReport": "SHOWAUDIOANALYSISREPORT",  #QCheckBox
            #"checkShowVideoAnalysisReport": "SHOWVIDEOANALYSISREPORT",  #QCheckBox

            # Manual options
            "ManualOptionsOutput":      "MANUALOPTIONSOUTPUT",      # QLineEdit
            "ManualOptionsInput":       "MANUALOPTIONSINPUT",       # QLineEdit

            # Streaming
            "ForceFormatInputVideo":    "FORCEFORMATINPUTVIDEO",    # QComboBox
            "ForceFormatInputAudio":    "FORCEFORMATINPUTAUDIO",    # QComboBox
            "streamInputVideo":         "STREAMINPUTVIDEO",         # QComboBox
            "streamInputAudio":         "STREAMINPUTAUDIO",         # QComboBox
            "streamRTMPUrl":            "STREAMRTMPURL",            # QLineEdit
            "streamKey":                "STREAMKEY",                # QLineEdit
            "streamAuthMode":           "STREAMAUTHMODE",           # QComboBox
            "streamUsername":           "STREAMUSERNAME",           # QLineEdit
            "streamPassword":           "STREAMPASSWORD",           # QLineEdit
            "checkIncludeTQS":          "INCLUDETQS",               # QCheckBox
            "checkLowLatencyInput":     "LOWLATENCYINPUT",          # QCheckBox
            "checkMapAVInputs":         "AUTOMAPAV",                # QCheckBox
            "tqsSizeCombo":             "TQSSIZE",                  # QComboBox
            "StreamMgrMode":            "STREAMMGRMODE",            # QComboBox
            "checkReadFilesRealTime":   "READFILESREALTIME",        # QCheckBox
            
            # Block A/V/S/D 
            "checkDisableVideo":        "DISABLEVIDEO",             # QCheckBox
            "checkDisableAudio":        "DISABLEAUDIO",             # QCheckBox
            "checkDisableSubs":         "DISABLESUBS",              # QCheckBox
            "checkDisableData":         "DISABLEDATA",              # QCheckBox
            
            #Recording Fields
            "RecordInput":              "RECORDINPUT",
            "RecordOutputFolder":       "RECORDFOLDER",
            "RecordFilename":           "RECORDFILENAME",
            
            # Pre/Post Processing Options Service Only
            "EnableFactory":            "ENABLEFACTORY",            # QCheckBox
            "DeleteConversionLogs":     "DELETECONVERSIONLOGS",     # QCheckBox
            "DeleteSource":             "DELETESOURCE",             # QCheckBox
            
            # Additional Output Options
            "checkMultiOutput":         "MULTIOUTPUT"               #QCheckBox          
        }



# --- 4) Codec / copy-lock mechanics ------------------------------------------
    # ============================
    #     Copy Codec Handlers 
    #   Ghosts related widgets 
    #   when codec "copy" is selected
    # ============================
    def _apply_group_copy_lock(self, names: list[str], *, is_copy: bool, clear_on_disable: bool):
        # Toggle widgets + their "l_<name>" labels; optionally clear values when disabling.
        for name in names:
            w = self._w(name)
            l = self._lbl(name)                 # <-- the "l_" lookup happens here
            self._set_enabled(w, not is_copy)
            self._set_enabled(l, not is_copy)
            if is_copy and clear_on_disable:
                self._clear_value(w)

    def _apply_filter_copy_lock(self, media, *, is_copy: bool, clear_on_disable: bool):
        for kind, button, collector, clear, preset_name, label, _ in self.FILTER_BUILDERS:
            if kind == media:
                # Never clear a button or label's text when disabling it.
                self._apply_group_copy_lock(
                    [button, clear, preset_name, label], is_copy=is_copy, clear_on_disable=False)
                self._apply_group_copy_lock(
                    [collector], is_copy=is_copy, clear_on_disable=clear_on_disable)
                if is_copy:
                    self._reset_filter_preset(self._w(preset_name))

    def _apply_video_copy_lock(self, *, clear_on_disable: bool):
        is_copy = self._is_copy_text(self._w("VideoCodec").currentText()) if self._w("VideoCodec") else False
        self._apply_group_copy_lock(VIDEO_COPY_WIDGETS, is_copy=is_copy, clear_on_disable=clear_on_disable)
        self._apply_filter_copy_lock("video", is_copy=is_copy, clear_on_disable=clear_on_disable)
        
        # Preserve the existing copy-codec policy for all five flag categories.
        for _, button, collector, clear, _ in self.FLAG_BUILDERS:
            self._apply_group_copy_lock(
                [button, clear], is_copy=is_copy, clear_on_disable=False)
            self._apply_group_copy_lock(
                [collector], is_copy=is_copy, clear_on_disable=clear_on_disable)

    def _apply_audio_copy_lock(self, *, clear_on_disable: bool):
        is_copy = self._is_copy_text(self._w("AudioCodec").currentText()) if self._w("AudioCodec") else False
        self._apply_group_copy_lock(AUDIO_COPY_WIDGETS, is_copy=is_copy, clear_on_disable=clear_on_disable)
        self._apply_filter_copy_lock("audio", is_copy=is_copy, clear_on_disable=clear_on_disable)

    def _on_vcodec_changed(self, new_text: str):
        # During factory load, never clear; just apply enabled/disabled state.
        if getattr(self, "_loading_factory", False):
            self._apply_video_copy_lock(clear_on_disable=False)
            return
        # On user change: clear dependents iff switching to "copy".
        self._apply_video_copy_lock(clear_on_disable=self._is_copy_text(new_text))

    def _on_acodec_changed(self, new_text: str):
        if getattr(self, "_loading_factory", False):
            self._apply_audio_copy_lock(clear_on_disable=False)
            return
        self._apply_audio_copy_lock(clear_on_disable=self._is_copy_text(new_text))

    # Method for ghosting the Lock Min/Max Bitrate whenever no VideoBitrate is selected.
    def _update_minmax_lock_state(self):
        has_bitrate = bool(self.VideoBitrate.currentText().strip())
        self.checkMatchMinMaxBitrate.setEnabled(has_bitrate)
        if not has_bitrate and self.checkMatchMinMaxBitrate.isChecked():
            self.checkMatchMinMaxBitrate.setChecked(False)
            
    # Method for ghosting the CFR rate whenever no FrameRate is selected.
    def _update_cfr_lock_state(self):
        has_framerate = bool(self.VideoFrameRate.currentText().strip())
        self.checkForceCFR.setEnabled(has_framerate)
        if not has_framerate and self.checkForceCFR.isChecked():
            self.checkForceCFR.setChecked(False)

# --- 5) Streaming helpers: selectors, table, state ---------------------------

    # ─────────────────────────────────────────────────────────────────────────────
    # Group membership (root lists) — labels auto-detected via l_<name>
    # Adjust names if you later rename widgets in Qt Designer.
    # ─────────────────────────────────────────────────────────────────────────────

    def _stream_controls_names(self):
        # Everything considered part of the Live Streaming Controls group.
        return [
            # Format selectors shared with streaming
            "ForceFormatInputVideo", "ForceFormatInputAudio",

            # Core streaming controls
            "streamRTMPUrl", "streamKey",
            "streamInputVideo", "streamInputAudio",
            "streamFactorySelect", "streamAuthMode",
            "streamUsername", "streamPassword",

            # TQS / mapping / latency / profiles, etc.
            "checkIncludeTQS", "tqsSizeCombo",
            "checkMapAVInputs", "checkLowLatencyInput",
            "streamInputProfile", "AddVideoStreamFile",

            # Buttons that follow mode (not the Stop buttons)
            "AddNewStream", "StartAllStreams",
            "checkReadFilesRealTime",
        ]

    def _record_controls_names(self):
        """Everything considered part of the Recording Settings group."""
        return [
            "groupRecordSettings",
            "RecordInput",
            "RecordOutputFolder",
            "RecordFilename",
            "buttonRecordOutputFolder",   # ← added
            "StartStopRecording",
            "RecordAudioSource",          # ← added (label optional)
            "PreviewRecInput",            # ← added (label optional)
            "RecordLog",
        ]

    def _stream_table_names(self):
        """
        The streams table group (row actions live here).
        We will override Stop buttons after group ghosting.
        """
        return [
            "groupStreamsTable",
            # If row action buttons are not children-only, include them explicitly:
            "StartStream", "StopStream", "StartAllStreams", "StopAllStreams",
        ]
    # ─────────────────────────────────────────────────────────────────────────────
    # Group ghosting helpers + unified mode gating
    # ─────────────────────────────────────────────────────────────────────────────

    def _get_stream_mode(self, *_):
        """
        Return one of the four canonical modes:
        'Off', 'Stream', 'Record', 'Record+Stream'
        Falls back to 'Off' if text isn't recognized.
        """
        mode_widget = getattr(self, "StreamMgrMode", None)
        if mode_widget is not None and hasattr(mode_widget, "currentText"):
            txt = (mode_widget.currentText() or "").strip()
            if txt in ("Off", "Stream", "Record", "Record+Stream"):
                return txt
        return "Off"

    # ============================
    #     Stream Tab Mode Handlers
    # ============================
    def _sync_stream_selector_to_builder(self, factory_name: str):
        """Preselect builder’s factory in streamFactorySelect if its mode != Off."""
        if not factory_name or not hasattr(self, "streamFactorySelect"):
            return
        try:
            mode = (self._read_stream_mode_from_factory(factory_name) or "").upper()
            if mode == "OFF":
                return
            # Make sure the selector is filtered & fresh (non-Off only)
            self._rebuild_stream_factory_selector()
            w = self.streamFactorySelect
            if hasattr(w, "findText"):
                idx = w.findText(factory_name)
                if idx >= 0:
                    w.setCurrentIndex(idx)
        except Exception:
            pass

    def _read_stream_mode_from_factory(self, name: str) -> str:
        """Return normalized STREAMMGRMODE for a factory name; '' if not found."""
        from pathlib import Path
        if not name:
            return ""
        root = self._factory_root()

        # support: plain file (no extension), <name>.factory, or <name>/factory
        candidates = [
            root / name,                   # plain file (your common case)
            root / f"{name}.factory",      # legacy/alt layout
            root / name / "factory",       # directory layout
        ]
        for p in candidates:
            if p.exists() and p.is_file():
                try:
                    for line in p.read_text(errors="ignore").splitlines():
                        line = line.strip()
                        if not line or line.startswith("#") or "=" not in line:
                            continue
                        k, v = line.split("=", 1)
                        if k.strip().upper() == "STREAMMGRMODE":
                            return (v or "").strip().upper()
                except Exception:
                    pass
        return ""

    def _rebuild_stream_factory_selector(self):
        """Populate streamFactorySelect with all factories where STREAMMGRMODE != OFF."""
        if not hasattr(self, "streamFactorySelect"):
            print("[stream] selector missing; skip")
            return

        root = self._factory_root()
        names = []
        if root.exists():
            for p in sorted(root.iterdir(), key=lambda x: x.name.lower()):
                if p.is_file() or p.is_dir():
                    fname = p.name if p.is_file() else p.name  # use visible file/dir name
                    mode = self._read_stream_mode_from_factory(fname)
                    if mode != "OFF":
                        names.append(fname)

        w = self.streamFactorySelect
        try: w.blockSignals(True)
        except Exception: pass
        if hasattr(w, "clear"): w.clear()
        for n in names:
            try: w.addItem(n)
            except Exception: pass
        try: w.blockSignals(False)
        except Exception: pass

        #print(f"[stream] rebuilt selector: {len(names)} factories (root={root})")
        if not names:
            try:
                all_entries = [p.name for p in sorted(root.iterdir())]
                print(f"[stream] note: directory contains {len(all_entries)} entries: {all_entries[:10]}…")
            except Exception:
                pass


    def _selected_stream_factory_name(self) -> str:
        """Get current text from streamFactorySelect (supports combo or list)."""
        if not hasattr(self, "streamFactorySelect"):
            return ""
        w = self.streamFactorySelect
        # QComboBox path
        if hasattr(w, "currentText"):
            return (w.currentText() or "").strip()
        # QListWidget/LB path
        try:
            item = w.currentItem()
            return (item.text() if item else "") .strip()
        except Exception:
            return ""

    def _stream_table_has_selection(self) -> bool:
        try:
            tbl = getattr(self, "streamTable", None)
            if tbl and tbl.selectionModel():
                return tbl.selectionModel().hasSelection()
        except Exception:
            pass
        return False

# --- 6) Streaming: actions & handlers ----------------------------------------

    def add_stream_to_table(self):
        row = self.streamTable.rowCount()
        self.streamTable.insertRow(row)

        # Assign stable row uid
        if not hasattr(self, "_stream_row_seq"):
            self._stream_row_seq = 0
        self._stream_row_seq += 1
        row_uid = self._stream_row_seq

        # Gather current UI values
        factory_name = self.streamFactorySelect.currentText().strip() if hasattr(self, "streamFactorySelect") else ""
        v_in   = self.streamInputVideo.text().strip()   if hasattr(self, "streamInputVideo") else ""
        a_in   = self.streamInputAudio.text().strip()   if hasattr(self, "streamInputAudio") else ""
        base   = self.streamRTMPUrl.text().strip()      if hasattr(self, "streamRTMPUrl")   else ""
        key    = self.streamKey.text().strip()          if hasattr(self, "streamKey")       else ""
        mux    = ""

        # Build full destination URL (with auth if streamAuthMode == 'url')
        full_url = base.rstrip("/")
        if key:
            full_url = f"{full_url}/{key}"

        if hasattr(self, "streamAuthMode") and self.streamAuthMode.currentText().strip() == "url":
            user = self.streamUsername.text().strip() if hasattr(self, "streamUsername") else ""
            pwd  = self.streamPassword.text().strip() if hasattr(self, "streamPassword") else ""
            if user and pwd and "@" not in full_url.split("://", 1)[-1]:
                scheme, rest = full_url.split("://", 1) if "://" in full_url else ("rtmp", full_url)
                full_url = f"{scheme}://{user}:{pwd}@{rest}"

        # Visible columns
        self.streamTable.setItem(row, 0, QTableWidgetItem(factory_name or "<factory>"))
        self.streamTable.setItem(row, 1, QTableWidgetItem(v_in))
        self.streamTable.setItem(row, 2, QTableWidgetItem(a_in))
        self.streamTable.setItem(row, 3, QTableWidgetItem(base))
        self.streamTable.setItem(row, 4, QTableWidgetItem(mux))
        self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Idle"))

        # Stash per-row metadata (Start/Stop read only from here)
        stream_data = {
            "row_uid":      row_uid,        # <— NEW
            "factory_name": factory_name,
            "video_input":  v_in,
            "audio_input":  a_in,
            "rtmp_url":     base,           # base without key
            "stream_key":   key,
            "output_url":   full_url,       # full destination
        }
        item0 = self.streamTable.item(row, 0)
        item0.setData(Qt.ItemDataRole.UserRole, stream_data)

        self.streamTable.setCurrentCell(row, 0)

    def start_all_streams(self):
        """Start every idle row using the exact same path as manual Start."""
        rows = self.streamTable.rowCount()
        started = 0

        for row in range(rows):
            # fetch per-row metadata and worker (if any)
            item0 = self.streamTable.item(row, 0)
            if not item0:
                continue
            sd = item0.data(Qt.ItemDataRole.UserRole)
            row_uid = sd.get("row_uid") if sd else None

            # skip rows that are already running
            worker = None
            if row_uid is not None and hasattr(self, "active_streams_by_row"):
                worker = self.active_streams_by_row.get(row_uid)
            if worker:
                continue  # already live/starting

            # ensure a status cell exists, then set Starting…
            if not self.streamTable.item(row, STATUS_COL):
                self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Starting..."))
            else:
                self.streamTable.item(row, STATUS_COL).setText("Starting...")

            # IMPORTANT: use the same function as the single-row Start button
            self.start_stream_for_row(row)
            started += 1

        if hasattr(self, "statusBar"):
            try:
                self.statusBar().showMessage(f"Started {started} stream(s)", 3000)
            except Exception:
                pass

            
    def start_selected_stream(self):
        row = self.streamTable.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Selection", "Please select a stream row.")
            return
        self.start_stream_for_row(row)

    def start_stream_for_row(self, row: int):
        self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Starting..."))

        item0 = self.streamTable.item(row, 0)
        stream_data = item0.data(Qt.ItemDataRole.UserRole) if item0 else None
        if not stream_data:
            self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Error: No data"))
            return

        row_uid = stream_data.get("row_uid")
        if row_uid is None:
            self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Error: No row uid"))
            return

        # Mirror (optional)
        if hasattr(self, "streamFactorySelect"):
            self.streamFactorySelect.setCurrentText(stream_data.get("factory_name", ""))
        if hasattr(self, "streamRTMPUrl"):
            self.streamRTMPUrl.setText(stream_data.get("rtmp_url", ""))
        if hasattr(self, "streamKey"):
            self.streamKey.setText(stream_data.get("stream_key", ""))
        
        # Build & launch (use core.build_streaming_command)
        factory_name = (stream_data.get("factory_name") or "").strip()
        factory_root = self.config.get("FactoryLocation") or "/opt/FreeFactory/Factories"
        factory_path = Path(factory_root) / factory_name
        factory_data = self.core.load_factory(factory_path)

        fmt_v = (self.ForceFormatInputVideo.currentText() or "").strip().lower()
        fmt_a = (self.ForceFormatInputAudio.currentText() or "").strip().lower()

        full_output_url = stream_data.get("output_url", "")
        
        re_files = bool(self.checkReadFilesRealTime.isChecked())
        
        cmd = self.core.build_streaming_command(
            factory_data,
            video_input=stream_data.get("video_input", ""),
            audio_input=stream_data.get("audio_input", ""),
            video_input_format=fmt_v,
            audio_input_format=fmt_a,
            output_url=full_output_url,
            re_for_file_inputs=re_files,
        )

        print("DEBUG Streaming CMD:", cmd)  # optional

        if not cmd:
            self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Error: Bad command"))
            return

        full_output_url = cmd[-1]
        worker = StreamWorker(cmd, full_output_url)

        # Promote status changes
        worker.output.connect(lambda line, r=row: self._maybe_mark_live(r, line))
        worker.output.connect(self.streamLogOutput.appendPlainText)
        worker.finished.connect(
            lambda: self._on_stream_finished(row, full_output_url, False)
        )
        worker.error.connect(
            lambda m: self.streamLogOutput.appendPlainText(f"🔴 {m}")
        )

        # Store both mappings:
        if not hasattr(self, "active_streams_by_row"):
            self.active_streams_by_row = {}
        self.active_streams_by_row[row_uid] = worker

        if not hasattr(self, "active_streams"):
            self.active_streams = {}
        self.active_streams[full_output_url] = worker  # keep legacy URL map for Stop All etc.

        worker.start()
        self.streamLogOutput.appendPlainText(f"🟢 Started stream (row {row_uid}): {full_output_url}")
        
        if hasattr(self, "statusBar"):
            try:
                self.statusBar().showMessage(f"Started stream (row {row_uid})", 3000)
            except Exception:
                pass

    def stop_all_streams(self):
        stop_all_streams(self)
        
        if hasattr(self, "statusBar"):
            try:
                self.statusBar().showMessage("All streams stopped", 3000)
            except Exception:
                pass


    def stop_selected_stream(self):
        row = self.streamTable.currentRow()
        if row < 0:
            return

        item0 = self.streamTable.item(row, 0)
        stream_data = item0.data(Qt.ItemDataRole.UserRole) if item0 else None
        if not stream_data:
            self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Stopped"))
            return

        row_uid = stream_data.get("row_uid")
        worker = None
        if hasattr(self, "active_streams_by_row"):
            worker = self.active_streams_by_row.get(row_uid)

        if not worker:
            # Already gone; just mark UI
            self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Stopped"))
            return

        worker.stop()  # _on_stream_finished will finalize state
        
        if hasattr(self, "statusBar"):
            try:
                self.statusBar().showMessage("Stream stopped", 3000)
            except Exception:
                pass
                


    def remove_selected_stream(self):
        selected_row = self.streamTable.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "No Selection", "Please select a stream to remove.")
            return

        item = self.streamTable.item(selected_row, 0)
        if not item:
            return

        stream_data = item.data(Qt.ItemDataRole.UserRole)
        if stream_data:
            row_uid = stream_data.get("row_uid")
            worker = None
            if hasattr(self, "active_streams_by_row"):
                worker = self.active_streams_by_row.pop(row_uid, None)

            # Best-effort stop & legacy cleanup
            if worker:
                try:
                    worker.stop()
                except Exception:
                    pass

            url = stream_data.get("output_url")
            if hasattr(self, "active_streams") and url:
                self.active_streams.pop(url, None)

            self.streamLogOutput.appendPlainText(f"🔴 Removed row {row_uid} ({url or ''})")

        self.streamTable.removeRow(selected_row)
        
        if hasattr(self, "statusBar"):
            try:
                self.statusBar().showMessage("Stream removed", 3000)
            except Exception:
                pass


    def _maybe_mark_live(self, row: int, line: str):
        """
        Promote 'Starting...' → 'Live' as soon as ffmpeg emits meaningful output.
        Mark 'Error' on obvious error lines. No stopping/cleanup here.
        """
        try:
            tbl = self.streamTable
            if row < 0 or row >= tbl.rowCount():
                return
            txt = (line or "").strip()
            # Error heuristics (local, immediate)
            low = txt.lower()
            if any(k in low for k in ("error", "failed", "permission denied", "no such file")):
                tbl.setItem(row, STATUS_COL, QTableWidgetItem("Error"))
                return

            # Flip to Live once real stderr arrives and we're still "Starting…"
            item = tbl.item(row, STATUS_COL)
            cur = (item.text() if item else "").strip().lower()
            if cur.startswith("starting"):
                if txt and not txt.startswith("ffmpeg version"):
                    tbl.setItem(row, STATUS_COL, QTableWidgetItem("Live"))
        except Exception:
            pass

    def _on_stream_finished(self, row: int, url: str, had_error: bool):
        # Resolve row_uid for cleanup
        row_uid = None
        try:
            item0 = self.streamTable.item(row, 0)
            sd = item0.data(Qt.ItemDataRole.UserRole) if item0 else None
            if sd:
                row_uid = sd.get("row_uid")
        except Exception:
            pass

        # Clean per-row map
        if row_uid is not None and hasattr(self, "active_streams_by_row"):
            self.active_streams_by_row.pop(row_uid, None)

        # Clean legacy URL map
        if hasattr(self, "active_streams") and url:
            self.active_streams.pop(url, None)

        # Update UI
        self.streamTable.setItem(row, STATUS_COL, QTableWidgetItem("Error" if had_error else "Stopped"))
        
        if hasattr(self, "statusBar"):
            try:
                self.statusBar().showMessage("Stream finished", 3000)
            except Exception:
                pass

    def _on_stream_error(self, row: int, url: str, msg: str):
        # Log the error and funnel to the same finisher with had_error=True
        self.streamLogOutput.appendPlainText(f"🔴 {msg}")
        self._on_stream_finished(row, url, had_error=True)

    def handle_stream_stopped(self, message):
        self.streamLogOutput.appendPlainText(f"🔴 Stream ended: {message}")

    def _on_add_video_stream_file(self):
        start_dir = getattr(self, "_last_stream_dir", os.path.expanduser("~"))
        fname, _ = QFileDialog.getOpenFileName(
            self,
            "Select video file to stream",
            start_dir,
            "Media files (*.mp4 *.mov *.mkv *.flv *.ts *.mxf *.avi *.webm *.m4v);;All files (*)",
        )
        if not fname:
            return

        # Fill the input box
        self.streamInputVideo.setText(fname)
        self._last_stream_dir = os.path.dirname(fname)
        
    def _on_add_audio_stream_file(self):
        start_dir = getattr(self, "_last_stream_dir", os.path.expanduser("~"))
        fname, _ = QFileDialog.getOpenFileName(
            self,
            "Select audio file to stream",
            start_dir,
            "Media files (*.flac *.mp3 *.aac *.wav *.ac3 *.dts *.m4a);;All files (*)",
        )
        if not fname:
            return

        # Fill the input box
        self.streamInputAudio.setText(fname)
        self._last_stream_dir = os.path.dirname(fname)
        

        # Ensure ForceFormatInputVideo == 'file' so core skips '-f' and TQS
        try:
            idx = self.ForceFormatInputVideo.findText("file")  # exact, lowercase
            if idx >= 0:
                self.ForceFormatInputVideo.setCurrentIndex(idx)
            elif self.ForceFormatInputVideo.isEditable():
                self.ForceFormatInputVideo.setEditText("file")
        except Exception:
            pass

        # nice UX ping
        if hasattr(self, "statusBar"):
            self.statusBar().showMessage("Selected stream file", 2000)
        
    
 # --- 7) Recording: actions, timer, errors ------------------------------------
 
    # ============================
    #     Recording Controls
    # ============================
    def _on_toggle_recording(self):
        # Stop?
        if getattr(self, "_recording_proc", None) and \
        self._recording_proc.state() != self._recording_proc.ProcessState.NotRunning:
            self._stop_recording_proc()
            self.statusBar().showMessage("Recording stopped", 3000)
            return

        # Start
        factory_name = self.FactoryFilename.text().strip()
        if not factory_name:
            QMessageBox.warning(self, "Recording", "Please select or create a factory first.")
            return

        # Load factory data
        factory_path = Path(self.config.get("FactoryLocation")) / factory_name
        factory_data = self.core.load_factory(factory_path)
        if not factory_data:
            QMessageBox.warning(self, "Recording", f"Failed to load factory: {factory_name}")
            return

        # Inputs & formats
        video_input = (self.RecordInput.text().strip() if hasattr(self, "RecordInput") else "") or ":0.0+0,0"
        video_fmt = "x11grab" if video_input.startswith(":") else "file"
        audio_input = ""
        audio_fmt = ""
        out_path = self._resolve_record_output_path()
        re_for_files = bool(getattr(self, "checkReadFilesRealTime", None) and self.checkReadFilesRealTime.isChecked())

        # Build command via core (reuses Builder settings: fps/size/bitrate/pix_fmt/etc.)
        cmd = self.core.build_recording_command(
            factory_data,
            video_input=video_input,
            audio_input=audio_input,
            video_input_format=video_fmt,
            audio_input_format=audio_fmt,
            output_path=str(out_path),
            re_for_file_inputs=re_for_files,
        )


        # Resolve ffmpeg program path from config or PATH
        ffmpeg_bin = (self.config.get("PathtoFFmpegGlobal") or "").strip()

        if not ffmpeg_bin:
            # use PATH
            program = shutil.which("ffmpeg") or "ffmpeg"
        else:
            # normalize, allow user to give "/usr/bin" or "/usr/bin/"
            p = ffmpeg_bin.rstrip("/")
            if os.path.isdir(p):
                p = os.path.join(p, "ffmpeg")
            program = p

        # If user gave just "ffmpeg" or a bare name, try PATH
        program = shutil.which(program) or program

        # Clean arguments (ensure they don't contain the program name)
        arguments = cmd
        if arguments and Path(arguments[0]).name.lower() in ("ffmpeg", "ffmpeg.exe"):
            arguments = arguments[1:]

        # Debug (just for visibility; args are passed as list, not this string)
        print(f"[record] launching: {program} " + " ".join(shlex.quote(a) for a in arguments))

        # Optional sanity check
        from PyQt6.QtCore import QFileInfo
        fi = QFileInfo(program)
        if not (fi.exists() and fi.isExecutable()):
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.critical(self, "Recording", f"ffmpeg not found or not executable:\n{program}")
            return

        # create the process and hook logs BEFORE starting
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardError.connect(
            lambda: print(bytes(proc.readAllStandardError()).decode("utf-8", "replace"), end="")
        )
        proc.errorOccurred.connect(self._on_record_error)
        proc.finished.connect(lambda code, _st: self._on_recording_finished(code))

        proc.start(program, arguments)

        if not proc.waitForStarted(3000):
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.critical(self, "Recording", f"Failed to start ffmpeg:\n{program}\n(see console for args)")
            return

        self._recording_proc = proc
        self.statusBar().showMessage(f"Recording → {Path(arguments[-1]).name}", 4000)
        self._update_record_button()
        self._style_record_button(True) # Make it red
        self._start_record_timer()


    def _on_recording_finished(self, code: int):
        self.statusBar().showMessage(
            "Recording finished" if code == 0 else f"Recording exited ({code})", 4000
        )
        self._stop_recording_proc()
        self._style_record_button(False) # Turn off Red
        self._stop_record_timer()
        
    ####### Recording Elapsed Time
    def _init_record_timer(self):
        """Call once during setup_ui()."""
        self._rec_timer = QTimer(self)
        self._rec_timer.setInterval(1000)  # 1s tick
        self._rec_timer.timeout.connect(self._tick_record_timer)
        self._rec_started_at = None
        # Optional: ensure label exists before we touch it
        if hasattr(self, "RecordElapsed") and self.RecordElapsed:
            try:
                self.RecordElapsed.setText("00:00:00")
            except Exception:
                pass

    def _start_record_timer(self):
        self._rec_started_at = time.monotonic()
        if hasattr(self, "RecordElapsed") and self.RecordElapsed:
            try:
                self.RecordElapsed.setText("00:00:00")
            except Exception:
                pass
        self._rec_timer.start()

    def _stop_record_timer(self):
        self._rec_timer.stop()
        self._rec_started_at = None

    def _tick_record_timer(self):
        if self._rec_started_at is None:
            return
        elapsed = int(time.monotonic() - self._rec_started_at)
        h, rem = divmod(elapsed, 3600)
        m, s = divmod(rem, 60)
        text = f"{h:02d}:{m:02d}:{s:02d}"
        if hasattr(self, "RecordElapsed") and self.RecordElapsed:
            try:
                self.RecordElapsed.setText(text)
            except Exception:
                pass

    def _stop_recording_proc(self):
        """Idempotent stop/cleanup for the recording QProcess."""
        proc = getattr(self, "_recording_proc", None)
        if not proc:
            return

        self._is_stopping_recording = True
        try:
            proc.write(b"q")
            proc.waitForFinished(500)
        except Exception:
            pass

        try:
            if proc.state() != proc.ProcessState.NotRunning:
                proc.terminate()                  # <— prefer graceful terminate
                if not proc.waitForFinished(800):
                    proc.kill()                   # <— only if needed
                    proc.waitForFinished(800)
        except Exception:
            pass

        try:
            proc.deleteLater()
        except Exception:
            pass

        self._recording_proc = None
        self._is_stopping_recording = False

        if not getattr(self, "_is_closing", False):
            self._update_record_button()


    def _on_record_error(self, err):
        if getattr(self, "_is_closing", False) or getattr(self, "_is_stopping_recording", False):
            return  # intentional shutdown — stay quiet
        print(f"[record] QProcess error: {err}")
        
    # Recording Button Toggle 
    def _update_record_button(self):
        # Treat presence of a running QProcess as “recording”
        running = getattr(self, "_recording_proc", None) and self._recording_proc.state() != self._recording_proc.ProcessState.NotRunning
        self.StartStopRecording.setText("Stop Recording" if running else "Start Recording")
    
    # Recording Button Red when Recording
    def _style_record_button(self, recording: bool):
        if recording:
            # vivid red, readable text, rounded, a bit of padding
            self.StartStopRecording.setStyleSheet("""
                QPushButton {
                    background: #c62828;
                    color: white;
                    border: 1px solid #7f1d1d;
                    border-radius: 6px;
                    padding: 4px 12px;
                    font-weight: 600;
                }
                QPushButton:hover { background: #b71c1c; }
                QPushButton:pressed { background: #8e1313; }
            """)
        else:
            self.StartStopRecording.setStyleSheet("")  # back to default theme

    # Fix for AttributeError: 'NoneType' object has no attribute 'deleteLater'

    # ============================
    #     Recording Mode Helpers 
    # ============================

    # Record Output Path
    def _resolve_record_output_path(self) -> Path:
        # Folder
        folder = (self.RecordOutputFolder.text().strip()
                if hasattr(self, "RecordOutputFolder") else "")
        if not folder:
            folder = str(Path.home() / "Videos" / "FreeFactory")
        folder_path = Path(folder)
        folder_path.mkdir(parents=True, exist_ok=True)

        # Filename template: defaults to %Y%m%d-%H%M%S_{factory}.mp4
        tmpl = (self.RecordFilename.text().strip()
                if hasattr(self, "RecordFilename") else "")
        if not tmpl:
            tmpl = "%Y%m%d-%H%M%S_{factory}.mp4"

        factory_name = self.FactoryFilename.text().strip() if hasattr(self, "FactoryFilename") else "factory"
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        fname = tmpl.replace("%Y%m%d-%H%M%S", ts).replace("{factory}", factory_name)
        if not fname.lower().endswith(".mp4"):
            fname += ".mp4"
        return folder_path / fname

    # Pick Recording Output Folder
    def _on_choose_record_output_folder(self):
        start_dir = self.RecordOutputFolder.text().strip() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "Choose Recording Folder", start_dir)
        if folder:
            self.RecordOutputFolder.setText(folder)


# --- 8) Conversion queue ------------------------------------------------------

    # ============================
    #     File Queue Handlers
    # ============================
    def _update_internal_factory_state(self):
        internal = self._loaded_factory_internal
        self._ghost_group_by_names(INTERNAL_FACTORY_WIDGETS, not internal)
        index = self.tabMain.indexOf(self.tabBatchFileProcessing)
        self.tabMain.setTabEnabled(index, not internal)
        enabled = internal and self._internal_worker is None and self._internal_live is None and not self._queue_active
        self.RunInternalFactory.setEnabled(enabled)
        self.internalOutputDestination.setEnabled(enabled)
        live_running = self._internal_live is not None and not self._internal_live["stopping"]
        file_running = self._internal_worker is not None and not self._internal_worker.isInterruptionRequested()
        self.buttonStopInternal.setEnabled(live_running or file_running)

    def run_internal_factory(self):
        if not self._loaded_factory_internal or self._internal_worker is not None or self._internal_live is not None or self._queue_active:
            return
        name = self._loaded_factory_name
        directory = self.core.factory_dir
        try:
            data = self.core.load_factory(directory / name)
            if str(data.get("FACTORYTYPE", "")).strip().lower() != "internal":
                raise ValueError("The saved Factory is no longer internal. Reload it first.")
        except Exception as exc:
            QMessageBox.warning(self, "Internal Factory", str(exc))
            return
        
        destination = self.internalOutputDestination.currentText()

        if destination in ("Live to FFplay", "Live to Decklink"):
            try:
                sink_cmd = None
                destination = self.internalOutputDestination.currentText().strip().lower()
                if destination == "live to decklink":
                    ffmpeg = (self.config.get("PathtoFFmpegGlobal") or "ffmpeg").strip() or "ffmpeg"
                    if os.path.isdir(ffmpeg):
                        ffmpeg = os.path.join(ffmpeg, "ffmpeg")
                    ffmpeg = shutil.which(ffmpeg) or ffmpeg
                    devices = self.core.get_decklink_devices(ffmpeg)
                    if len(devices) == 1:
                        device = devices[0][0]
                    else:
                        choices = {f"{name} [{handle}]": handle for handle, name in devices}
                        choice, ok = QInputDialog.getItem(self, "DeckLink", "Output device:", list(choices), 0, False)
                        if not ok:
                            return
                        device = choices[choice]
                    sink_cmd = self.core.build_decklink_output_command(data, ffmpeg, device)
                self.start_internal_live(data, name, sink_cmd=sink_cmd)
            except Exception as exc:
                QMessageBox.warning(self, "Internal Factory", str(exc))
            return

        if not (data.get("ENCODELENGTH") or "").strip():
            reply = QMessageBox.warning(
                self, "No Encode Length Specified",
                "This Internal Factory has no Encode Length.\n\n"
                "Rendering may continue indefinitely and fill the disk.\n"
                "Do you wish to continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self._internal_worker = InternalFactoryWorker(name, directory, self)
        self._internal_worker.result.connect(self._internal_factory_result)
        self._internal_worker.finished.connect(self._internal_factory_finished)
        self._update_internal_factory_state()
        self.statusBar().showMessage(f"Running Internal Factory: {name}")
        self._internal_worker.start()

    # ============================
    #   Internal Factory Live Playback
    # ============================
    def start_internal_live(self, data, name, *, sink_cmd=None):
        if sink_cmd is None:
            cmd = self.core.build_internal_live_command(data, name)
            sink_cmd = ["ffplay", *self.core.build_ffplay_args(["-i", "pipe:0"])]
            destination = "FFplay"
        else:
            cmd = self.core.build_internal_live_command(data, name, pixel_format="uyvy422")
            cmd[0] = sink_cmd[0]
            destination = "DeckLink"
        producer, player = QProcess(self), QProcess(self)
        producer.setStandardOutputProcess(player)
        player.setStandardOutputFile(QProcess.nullDevice())
        processes = (producer, player)
        idle = QProcess.ProcessState.NotRunning
        session = {"stopping": False}
        logs = {}
        error = ""

        def cleanup():
            if self._internal_live is not session or any(p.state() != idle for p in processes):
                return
            self._internal_live = None
            for p in processes:
                p.deleteLater()
            self._update_internal_factory_state()
            self.statusBar().showMessage(f"Live playback ended: {name}", 10000)
            if error:
                QMessageBox.warning(self, "Internal Factory playback failed", error)

        def stop(force=False):
            if self._internal_live is not session:
                return
            if not force:
                if session["stopping"]:
                    return
                session["stopping"] = True
                self._update_internal_factory_state()
                QTimer.singleShot(1500, lambda: stop(True))
            for p in processes:
                if p.state() != idle:
                    p.kill() if force else p.terminate()
            cleanup()

        def read(p):
            chunk = bytes(p.readAllStandardError()).decode("utf-8", "replace")
            logs[p] = (logs.get(p, "") + chunk)[-8192:]
            return logs[p]

        def finished(p, code, status):
            nonlocal error
            if self._internal_live is not session:
                return
            diagnostic = read(p)
            if not session["stopping"]:
                failed = code != 0 or status != QProcess.ExitStatus.NormalExit
                if failed and (p is player or "broken pipe" not in diagnostic.lower()):
                    error = diagnostic or f"{p.program()} exited with code {code}"
                if p is player or error:
                    stop()
            cleanup()

        def failed_start(p, kind):
            nonlocal error
            if self._internal_live is session and not session["stopping"] and kind == QProcess.ProcessError.FailedToStart:
                error = f"{p.program()}: {p.errorString()}"
                stop()

        def start_producer():
            if self._internal_live is session and not session["stopping"]:
                producer.start(cmd[0], cmd[1:])

        session["stop"] = stop
        self._internal_live = session
        for p in processes:
            p.readyReadStandardError.connect(lambda p=p: read(p))
            p.finished.connect(lambda code, status, p=p: finished(p, code, status))
            p.errorOccurred.connect(lambda kind, p=p: failed_start(p, kind))
        player.started.connect(start_producer)
        self._update_internal_factory_state()
        self.statusBar().showMessage(f"Playing Internal Factory: {name} → {destination}")
        player.start(sink_cmd[0], sink_cmd[1:])

    def stop_internal_live(self):
        if self._internal_live is not None:
            self._internal_live["stop"]()

    def stop_internal_factory(self):
        if self._internal_live is not None:
            self.stop_internal_live()
        elif self._internal_worker is not None:
            self._internal_worker.requestInterruption()
            self._update_internal_factory_state()
            self.statusBar().showMessage("Stopping Internal Factory...")

    def _internal_factory_result(self, rc, error):
        name = self._internal_worker.name
        if rc == 130:
            self.statusBar().showMessage(f"Internal Factory stopped: {name}", 10000)
        elif rc == 0:
            self.statusBar().showMessage(f"Internal Factory completed: {name}", 10000)
        else:
            self.statusBar().showMessage(f"Internal Factory failed: {name}", 10000)
            QMessageBox.warning(self, "Internal Factory failed", error or f"FFmpeg exited with code {rc}. See the conversion log.")

    def _internal_factory_finished(self):
        worker = self._internal_worker
        self._internal_worker = None
        worker.deleteLater()
        self._update_internal_factory_state()

    def _allow_factory_change(self):
        if self._queue_active or self._internal_worker is not None or self._internal_live is not None:
            QMessageBox.warning(self, "Conversion active", "Wait for the active conversion to finish before changing Factories.")
            return False
        if self.conversionQueueTable.rowCount():
            reply = QMessageBox.question(self, "Clear batch queue?", "Changing the Factory requires clearing the current batch queue. Continue?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                return False
            self.clear_conversion_queue()
        return True

    def _set_queue_active(self, active):
        self._queue_active = active
        for name in ("startQueueButton", "clearQueueButton", "removeFromQueueButton", "queueDropZone", "listFactoryFiles", "FactoryFilename"):
            self._set_enabled(self._w(name), not active)
        self._update_internal_factory_state()

    def start_conversion_queue(self):
        if self._loaded_factory_internal or self._queue_active or self._internal_worker is not None or not self.conversionQueueTable.rowCount():
            return
        self.queue_paused = False
        self.pauseQueueButton.setText("Pause Queue")
        self._set_queue_active(True)
        self.current_queue_index = 0
        self.run_next_in_queue()

    def pause_or_resume_queue(self):
        if not self._queue_active:
            return
        self.queue_paused = not self.queue_paused
        if self.queue_paused:
            self.pauseQueueButton.setText("Resume Queue")
        else:
            self.pauseQueueButton.setText("Pause Queue")
            self.run_next_in_queue()

    def run_next_in_queue(self):
        if not self._queue_active or self._queue_worker_busy:
            return
        if self.current_queue_index >= self.conversionQueueTable.rowCount():
            self.conversionProgressBar.setValue(100)
            self._set_queue_active(False)
            return
        if self.queue_paused:
            return

        try:
            input_path = self.conversionQueueTable.item(self.current_queue_index, 0).text()
            output_path = self.conversionQueueTable.item(self.current_queue_index, 1).text()
            factory_name = self.FactoryFilename.text().strip()
            factory_path = Path(self.config.get("FactoryLocation")) / factory_name
            factory_data = self.core.load_factory(factory_path)
        
            runtime_factory = self._with_runtime_analysis_flags(factory_data)
            cmd = self.core.build_ffmpeg_command(input_path, runtime_factory)
            #cmd = self.core.build_ffmpeg_command(input_path, factory_data)
            report_path = self.core.get_analysis_report_path(input_path, runtime_factory)

            self.conversionQueueTable.setItem(self.current_queue_index, 2, QTableWidgetItem("Processing..."))

            if not cmd or not isinstance(cmd, (list, tuple)):
                raise ValueError("Invalid command passed to FFmpegWorker.")

            self.worker = FFmpegWorker(cmd, report_path=report_path)
            self.worker.result.connect(self.handle_worker_result)
            self.worker.finished.connect(self.worker.deleteLater)
            self._queue_worker_busy = True
            self.worker.start()

        except Exception as e:
            self.dropZone.appendPlainText(f"⚠️ Exception preparing command: {e}")
            self.worker = None
            self._queue_worker_busy = False
            self._set_queue_active(False)

    def handle_worker_result(self, returncode, stdout, stderr):
        self._queue_worker_busy = False
        status = "✅ Done" if returncode == 0 else f"❌ Failed"
        if returncode != 0:
            print(f"[FFmpeg stderr]: {stderr}")

        self.conversionQueueTable.setItem(self.current_queue_index, 2, QTableWidgetItem(status))
        progress = int((self.current_queue_index + 1) / self.conversionQueueTable.rowCount() * 100)
        self.conversionProgressBar.setValue(progress)
        self.current_queue_index += 1
        QTimer.singleShot(200, self.run_next_in_queue)

    def clear_conversion_queue(self):
        if self._queue_active:
            return
        self.conversionQueueTable.setRowCount(0)
        self.conversionProgressBar.setValue(0)

    def remove_selected_from_queue(self):
        if self._queue_active:
            return
        selected_rows = set()
        for item in self.conversionQueueTable.selectedItems():
            selected_rows.add(item.row())
        for row in sorted(selected_rows, reverse=True):
            self.conversionQueueTable.removeRow(row)
    # ============================
    #     Drag and Drop Logic
    # ============================
    # Handle Drag and Drop to FFPlay 
    def handle_dropped_files_ffplay(self, files):

        mode = self.FFPlayOptions.currentText()

        for file_path in files:
            if not Path(file_path).is_file():
                continue

            success, pid = self.core.play_file(file_path, mode)

            if not success:
                QMessageBox.warning(
                    self,
                    "FFplay Error",
                    "Unable to launch FFplay.\n"
                    "Please verify that FFplay is installed."
                )
                return
    
    # Handle Drag and Drop Conversion  
    def handle_dropped_files(self, files):
        if self._loaded_factory_internal:
            return
        if not self.listFactoryFiles.currentItem():
            QMessageBox.warning(self, "No Factory Selected", "Please select a factory before dropping files.")
            return

        factory_name = self.FactoryFilename.text().strip()
        available_factories = [Path(f).name for f in self.core.factory_files]

        if not factory_name or factory_name not in available_factories:
            QMessageBox.warning(self, "Invalid Factory", "Selected factory configuration is invalid.")
            return

        factory_path = Path(self.config.get("FactoryLocation")) / factory_name
        factory_data = self.core.load_factory(factory_path)

        for file_path in files:
            self.dropZone.appendPlainText(f"🔄 Processing: {file_path}")
            try:
                runtime_factory = self._with_runtime_analysis_flags(factory_data)
                cmd = self.core.build_ffmpeg_command(file_path, runtime_factory)
                #cmd = self.core.build_ffmpeg_command(file_path, factory_data)
                report_path = self.core.get_analysis_report_path(file_path, runtime_factory)
                
                self.dropZone.appendPlainText(f"⚙️ Running command:{' '.join(cmd)}")

                thread = QThread()
                worker = FFmpegWorkerZone(cmd, report_path=report_path)
                worker.moveToThread(thread)

                worker.finished.connect(lambda msg, fp=file_path: self.dropZone.appendPlainText(f"{msg}✔️ File: {fp}"))
                worker.error.connect(lambda msg, fp=file_path: self.dropZone.appendPlainText(f"{msg}❌ File: {fp}"))

                thread.started.connect(worker.run)
                worker.finished.connect(thread.quit)
                worker.error.connect(thread.quit)
                worker.finished.connect(worker.deleteLater)
                worker.error.connect(worker.deleteLater)
                thread.finished.connect(thread.deleteLater)

                thread.start()
                self.active_threads.append((thread, worker))

                def cleanup():
                    self.active_threads = [(t, w) for (t, w) in self.active_threads if t != thread]

                thread.finished.connect(cleanup)

            except Exception as e:
                self.dropZone.appendPlainText(f"⚠️ Exception preparing command: {str(e)}")

    def handle_dropped_files_to_queue(self, files):
        if self._loaded_factory_internal or self._queue_active:
            return
        if not self.listFactoryFiles.currentItem():
            QMessageBox.warning(self, "No Factory Selected", "Please select a factory before dropping files.")
            return

        factory_name = self.FactoryFilename.text().strip()
        available_factories = [Path(f).stem for f in self.core.factory_files]

        if not factory_name or factory_name not in available_factories:
            QMessageBox.warning(self, "Invalid Factory", "Selected factory configuration is invalid.")
            return

        factory_path = Path(self.config.get("FactoryLocation")) / factory_name
        factory_data = self.core.load_factory(factory_path)

        for input_path in files:
            runtime_factory = self._with_runtime_analysis_flags(factory_data)
            cmd = self.core.build_ffmpeg_command(input_path, runtime_factory)
            #cmd = self.core.build_ffmpeg_command(input_path, factory_data)
            output_path = cmd[-1]
            self.add_file_to_queue(input_path, output_path)


    def add_file_to_queue(self, input_path, output_path):
        row_position = self.conversionQueueTable.rowCount()
        self.conversionQueueTable.insertRow(row_position)
        self.conversionQueueTable.setItem(row_position, 0, QTableWidgetItem(str(input_path)))
        self.conversionQueueTable.setItem(row_position, 1, QTableWidgetItem(str(output_path)))
        self.conversionQueueTable.setItem(row_position, 2, QTableWidgetItem("Queued"))

# --- 9) Factories: CRUD & list ------------------------------------------------

    # ============================
    #     Factory Management
    # ============================
    def save_current_factory(self):
        """
        Save the current factory to disk.
        - Uses ordered _combo_key_map() for primary fields
        - Preserves trailing slashes on NOTIFY/OUTPUT dirs
        - Keeps admin flags (DeleteSource, etc.)
        - Omits deprecated fields entirely
        """
        if not self._allow_factory_change():
            return
        filename = self.FactoryFilename.text().strip()
        if not filename:
            QMessageBox.warning(self, "Missing Filename", "Please provide a factory filename.")
            return

        # Normalize the two directory fields (preserve trailing '/')
        notify_dir = (self.NotifyDirectory.text() or "").strip()
        output_dir = (self.OutputDirectory.text() or "").strip()
        if notify_dir and not notify_dir.endswith("/"):
            notify_dir += "/"
        if output_dir and not output_dir.endswith("/"):
            output_dir += "/"

        combo_key_map = self._combo_key_map()
        lines: list[str] = []

        # 1) Primary fields written in the order of the map
        for obj_name, key in combo_key_map.items():
            w = getattr(self, obj_name, None) or self.findChild(
                (QLineEdit, QPlainTextEdit, QComboBox, QCheckBox), obj_name
            )
            if not w:
                continue

            if isinstance(w, QLineEdit):
                val = (w.text() or "").strip()
            elif isinstance(w, QPlainTextEdit):
                val = " ".join(w.toPlainText().splitlines()).strip()
            elif isinstance(w, QComboBox):
                val = (w.currentText() or "").strip()
            elif isinstance(w, QCheckBox):
                val = "True" if w.isChecked() else "False"
            else:
                continue

            if key == "NOTIFYDIRECTORY":
                val = notify_dir
            elif key == "OUTPUTDIRECTORY":
                val = output_dir

            lines.append(f"{key}={val}")

        # 2) Admin flags intentionally *not* in the map (factory-level)
        #lines += [
            #f"DELETESOURCE={'Yes' if getattr(self, 'DeleteSource', None) and self.DeleteSource.isChecked() else 'No'}",
            #f"DELETECONVERSIONLOGS={'Yes' if getattr(self, 'DeleteConversionLogs', None) and self.DeleteConversionLogs.isChecked() else 'No'}",
            #f"ENABLEFACTORY={'Yes' if getattr(self, 'EnableFactory', None) and self.EnableFactory.isChecked() else 'No'}",
            #f"FREEFACTORYACTION={'Encode' if getattr(self, 'ActionEncode', None) and self.ActionEncode.isChecked() else 'Copy'}",
            #f"ENABLEFACTORYLINKING={'Yes' if getattr(self, 'EnableFactoryLinking', None) and self.EnableFactoryLinking.isChecked() else 'No'}",
        #]

        # 3) Optional: Streaming factory name if present
        if hasattr(self, "StreamingFactoryName"):
            val = (self.StreamingFactoryName.text() or "").strip()
            lines.append(f"STREAMINGFACTORYNAME={val}")

        # 4) Write file + refresh UI
        factory_path = self.core.factory_dir / filename
        try:
            factory_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.factory_dirty = False
            self._loaded_factory_name = filename
            self._loaded_factory_internal = self.FactoryType.currentText().strip().lower() == "internal"
            self._update_internal_factory_state()

            self.listFactoryFiles.clear()
            self.populate_factory_list()
            QMessageBox.information(self, "Factory Saved", f"Factory saved: {filename}")

            matches = self.listFactoryFiles.findItems(filename, Qt.MatchFlag.MatchExactly)
            if matches:
                self.listFactoryFiles.setCurrentItem(matches[0])
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Failed to save factory:\n{e}")

    def delete_current_factory(self):
        if not self._allow_factory_change():
            return
        factory_name = self.FactoryFilename.text().strip()
        if not factory_name:
            return

        reply = QMessageBox.question(
            self,
            "Delete Factory?",
            f"Are you sure you want to delete factory:\n\n{factory_name}\n\n"
            "This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        self.core.delete_factory_file(factory_name)
        self._loaded_factory_name = None
        self._loaded_factory_internal = False
        self._update_internal_factory_state()
        self.populate_factory_list()
        self.FactoryFilename.clear()

        # Clear all fields on delete
        for field in self.findChildren((QLineEdit, QPlainTextEdit)):
            field.clear()
            
        self.ManualOptionsInput.clear()
        self.ManualOptionsOutput.clear()

        QMessageBox.information(
            self,
            "Deleted",
            f"Factory '{factory_name}' has been deleted."
        )





    def new_factory(self):
        if not self._allow_factory_change():
            return
        self._loaded_factory_name = None
        self._loaded_factory_internal = False
        self._update_internal_factory_state()
        # Clear current builder fields first
        self.FactoryFilename.clear()
        self.FactoryDescription.clear()
        self.listFactoryFiles.clearSelection()

        for parent_tab in (self.tabFactoryBuilder, self.tabStreamRecordMgr):
            for field in parent_tab.findChildren((QLineEdit, QPlainTextEdit)):
                field.clear()
                
        self.ManualOptionsInput.clear()
        self.ManualOptionsOutput.clear()

        self.streamUsername.clear()
        self.streamPassword.clear()

        # New Factory dialog
        dlg = QDialog(self)
        dlg.setWindowTitle("New Factory")
        dlg.setMinimumWidth(500)

        layout = QVBoxLayout(dlg)
        form = QFormLayout()

        name_edit = QLineEdit()
        outdir_edit = QLineEdit()
        desc_edit = QLineEdit()

        # Pre-fill from Global Settings DefaultOutputPath if available
        try:
            outdir_edit.setText(self.DefaultOutputPath.text().strip())
        except Exception:
            pass

        browse_btn = QPushButton("Browse...")

        def browse_output_dir():
            path = QFileDialog.getExistingDirectory(
                dlg,
                "Select Output Directory",
                outdir_edit.text().strip()
            )
            if path:
                outdir_edit.setText(path)

        browse_btn.clicked.connect(browse_output_dir)

        form.addRow("Factory Filename:", name_edit)
        form.addRow("Output Directory:", outdir_edit)
        form.addRow("", browse_btn)
        form.addRow("Description (Optional):", desc_edit)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        layout.addWidget(buttons)

        def validate_and_accept():
            factory_name = name_edit.text().strip()
            output_dir = outdir_edit.text().strip()

            if not factory_name:
                QMessageBox.warning(
                    dlg,
                    "Missing Factory Filename",
                    "Please enter a factory filename."
                )
                return

            invalid_chars = '/\\:*?"<>|'
            if any(c in factory_name for c in invalid_chars):
                QMessageBox.warning(
                    dlg,
                    "Invalid Factory Filename",
                    'Factory filenames cannot contain: / \\ : * ? " < > |'
                )
                return

            if not output_dir:
                QMessageBox.warning(
                    dlg,
                    "Missing Output Directory",
                    "Please select an output directory."
                )
                return

            if not os.path.isdir(output_dir):
                QMessageBox.warning(
                    dlg,
                    "Invalid Output Directory",
                    "The selected output directory does not exist."
                )
                return

            dlg.accept()

        buttons.accepted.connect(validate_and_accept)
        buttons.rejected.connect(dlg.reject)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            if hasattr(self, "statusBar"):
                self.statusBar().showMessage("New Factory canceled", 5000)
            return

        # Apply dialog values to the freshly-cleared builder
        self.FactoryFilename.setText(name_edit.text().strip())

        try:
            self.OutputDirectory.setText(outdir_edit.text().strip())
        except Exception:
            pass

        try:
            self.FactoryDescription.setText(desc_edit.text().strip())
        except Exception:
            pass

        # Snap tabs to defaults for a fresh factory
        try:
            main = self.tabWidgetMain
            main.setCurrentIndex(main.indexOf(self.tabVideo))
        except Exception:
            pass

        try:
            adv = self.tabWidgetVideoAdvanced
            adv.setCurrentIndex(adv.indexOf(self.tabGopFrame))
        except Exception:
            pass

        try:
            self.StreamMgrMode.setCurrentIndex(0)
            if hasattr(self, "update_stream_ui_state"):
                self.update_stream_ui_state()
        except Exception:
            pass

        try:
            self.ForceFormatInputVideo.setCurrentIndex(-1)
            self.ForceFormatInputVideo.setEditText("")
            self.ForceFormatInputAudio.setCurrentIndex(-1)
            self.ForceFormatInputAudio.setEditText("")
        except Exception:
            pass

        try:
            self.checkReadFilesRealTime.setChecked(False)
        except Exception:
            pass

        # Clear all checkboxes
        for parent_tab in (self.tabFactoryBuilder, self.tabStreamRecordMgr):
            for box in parent_tab.findChildren(QCheckBox):
                self._clear_value(box)

        # Re-enable default checkboxes
        try:
            self.EnableFactory.setChecked(True)
            self.DeleteConversionLogs.setChecked(True)
            self.DeleteSource.setChecked(True)
        except Exception:
            pass

        if hasattr(self, "statusBar"):
            try:
                self.statusBar().showMessage(
                    "New Factory started — save when finished",
                    5000
                )
            except Exception:
                pass















    def load_selected_factory(self, item):
        if not self._allow_factory_change():
            matches = self.listFactoryFiles.findItems(self._loaded_factory_name or "", Qt.MatchFlag.MatchExactly)
            if matches:
                self.listFactoryFiles.setCurrentItem(matches[0])
            else:
                self.listFactoryFiles.clearSelection()
            return
        self.PreviewCommandLine.clear()
        factory_name = item.text()
        factory_path = Path(self.config.get("FactoryLocation")) / factory_name
        factory_data = self.core.load_factory(factory_path)

        if not factory_data:
            QMessageBox.warning(self, "Error", f"Failed to load factory: {factory_name}")
            return

        self.FactoryFilename.setText(factory_name)
        self.factory_dirty = False
   
        combo_key_map = self._combo_key_map()

        DEFAULTS = {
            "STREAMINGFACTORYNAME": "",
            "INCLUDETQS":           "True",   # Designer default = checked
            "TQSSIZE":              "512",    # Designer default
            "LOWLATENCYINPUT":      "False",
            "AUTOMAPAV":            "False",
        }

        for w in self.findChildren((QLineEdit, QPlainTextEdit, QComboBox, QCheckBox)):
            key = combo_key_map.get(w.objectName())
            if not key:
                continue
            raw = (factory_data.get(key, DEFAULTS.get(key, "")) or "")

            if isinstance(w, QLineEdit):
                w.setText(raw)
                
            elif isinstance(w, QPlainTextEdit):
                w.setPlainText(str(raw))

            elif isinstance(w, QComboBox):
                val = (raw or "").strip()
                if val == "":
                    if w.isEditable():
                        w.setEditText("")
                        w.setCurrentIndex(-1)
                    elif w.count() > 0:
                        w.setCurrentIndex(0)
                    continue
                idx = w.findText(val)
                if idx < 0:
                    w.addItem(val)
                    idx = w.findText(val)
                w.setCurrentIndex(idx)

            elif isinstance(w, QCheckBox):
                s = str(raw).strip().lower()
                w.setChecked(s in ("true", "1", "yes", "on"))
                
            # Load checkMatchMinMaxBitrate manually (if not in combo_key_map)
            #if hasattr(self, "checkMatchMinMaxBitrate"):
            #    val = factory_data.get("MATCHMINMAXBITRATE", "").strip().lower()
            #    self.checkMatchMinMaxBitrate.setChecked(val in ("true", "1", "yes", "on"))
        # Restore collectors verbatim after codec signals have finished firing.
        # No checkbox reconstruction: preserve order, signs and manual flags.
        for _, _, collector_name, _, key in self.FLAG_BUILDERS:
            collector = self._w(collector_name)
            if collector is not None:
                collector.setText(factory_data.get(key, "") or "")

        # Restore filter chains after codec signals, just like the flags.
        # Keep the exact Factory value (including escaped/quoted expressions).
        for _, _, collector_name, _, preset_name, _, key in self.FILTER_BUILDERS:
            collector = self._w(collector_name)
            if collector is not None:
                collector.setText(factory_data.get(key, "") or "")
                self._reset_filter_preset(self._w(preset_name))

        self._sync_stream_selector_to_builder(factory_name)
        self.update_stream_ui_state()
        
        self._apply_video_copy_lock(clear_on_disable=False)
        self._apply_audio_copy_lock(clear_on_disable=False)
        
        self.update_factory_summary(factory_data)
        self._loaded_factory_name = factory_name
        self._loaded_factory_internal = str(factory_data.get("FACTORYTYPE", "")).strip().lower() == "internal"
        self._update_internal_factory_state()



    def _on_factory_type_filter_activated(self, *_):
        # Only user selection of a type should refresh the filter; loading a
        # Factory also changes FactoryType, and must not trigger a refresh.
        if self.checkFilterByType.isChecked():
            self.populate_factory_list()

    def populate_factory_list(self, *_):
        self.core.reload_factory_files()
        selected = self.listFactoryFiles.currentItem()
        selected_name = selected.text() if selected else None
        filter_enabled = self.checkFilterByType.isChecked()
        chosen_type = self.FactoryType.currentText().strip()
        allowed_names = None
        if filter_enabled:
            # Reuse the same FACTORYTYPE matching logic as the CLI.
            allowed_names = set(list_factories_by_type(
                self.core.factory_dir, factory_type=chosen_type
            ))

        self.listFactoryFiles.clear()
        for path in sorted(self.core.factory_files, key=lambda p: p.name.lower()):
            if allowed_names is not None and path.name not in allowed_names:
                continue
            self.listFactoryFiles.addItem(path.name)

        if selected_name:
            matches = self.listFactoryFiles.findItems(selected_name, Qt.MatchFlag.MatchExactly)
            if matches:
                self.listFactoryFiles.setCurrentItem(matches[0])
            


# --- 10) Paths, notify folders, global config --------------------------------
    # ============================
    #     Global Config Logic
    # ============================
    # this directory dialog was changed on 2026-05-29 to allow hidden folders
    def select_factories_directory(self):
        dialog = QFileDialog(self, "Select Factories Directory")

        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)

        dialog.setFilter(
            QDir.Filter.AllDirs |
            QDir.Filter.Hidden |
            QDir.Filter.NoDotAndDotDot
        )

        if dialog.exec():
            directory = dialog.selectedFiles()[0]
            self.PathtoFactoriesGlobal.setText(directory)
            
    # this directory dialog was added on 2026-09-12 and adds the Default Output Path code to the button.
    def select_default_output_path(self):
        dialog = QFileDialog(self, "Select Default Output Path")

        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)

        dialog.setFilter(
            QDir.Filter.AllDirs |
            QDir.Filter.Hidden |
            QDir.Filter.NoDotAndDotDot
        )

        if dialog.exec():
            directory = dialog.selectedFiles()[0]
            self.PathtoFactoriesGlobal.setText(directory)
            
    def select_notify_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "Select Notify Directory")
        if directory:
            self.NotifyDirectory.setText(directory)

    def select_output_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "Select Output Directory")
        if directory:
            self.OutputDirectory.setText(directory)

    def _add_notify_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Add Notify Folder")
        if d:
            d = d.rstrip("/")
            if not any(self.listNotifyFolders.item(i).text() == d for i in range(self.listNotifyFolders.count())):
                self.listNotifyFolders.addItem(d)

    def _remove_notify_folder(self):
        for item in self.listNotifyFolders.selectedItems():
            self.listNotifyFolders.takeItem(self.listNotifyFolders.row(item))    
    
    
    def save_global_config(self):
        self.config.set("CompanyNameGlobal", self.CompanyNameGlobal.text())
        self.config.set("AppleDelaySeconds", self.AppleDelaySecondsGlobal.text())
        self.config.set("DefaultFactory", self.DefaultFactoryGlobal.currentText())
        self.config.set("FactoryLocation", self.PathtoFactoriesGlobal.text().strip())
        self.config.set("PathtoFFmpegGlobal", self.PathtoFFmpegGlobal.text().strip())
        self.database_manager.refresh()
        self.config.set("DefaultOutputPath", self.DefaultOutputPath.text().strip())

 
        # CPU/GPU concurrency with safe parsing
        try:
            cpu_n = max(1, int(self.CpuMaxConcurrentJobsGlobal.value()))
        except Exception:
            cpu_n = 1
        try:
            gpu_n = max(1, int(self.GpuMaxConcurrentJobsGlobal.value()))
        except Exception:
            gpu_n = 2
        # Global total concurrency (0 = unlimited)
        try:
            total_n = int(self.MaxConcurrentJobsGlobal.value())
        except Exception:
            total_n = 0
        if total_n < 0:
            total_n = 0
        
        self.config.set("MaxConcurrentJobsCPU", str(cpu_n))
        self.config.set("MaxConcurrentJobsGPU", str(gpu_n))
        self.config.set("MaxConcurrentJobs", str(total_n))


        # keep the existing global fallback too
        raw = (self.CpuMaxConcurrentJobsGlobal.text() or "").strip()
        if raw.isdigit():
            self.config.set("MaxConcurrentJobsCPU", raw)

        raw = (self.GpuMaxConcurrentJobsGlobal.text() or "").strip()
        if raw.isdigit():
            self.config.set("MaxConcurrentJobsGPU", raw)
            
            

        # Inside your "save global config" method:
        folders = [self.listNotifyFolders.item(i).text().strip()
                for i in range(self.listNotifyFolders.count())
                if self.listNotifyFolders.item(i).text().strip()]
        self.config.set_notify_folders(folders)

        # Update the runner shell script line
        from ffnotifyservice import write_notify_runner_sh
        write_notify_runner_sh(self)

        self.config.save()
        QMessageBox.information(self, "Saved", "Global settings saved to ~/.freefactoryrc")

    def _factory_root(self) -> Path:
        return Path(self.config.get("FactoryLocation", "/opt/FreeFactory/Factories"))


# --- 11) Commands & help / dialogs -------------------------------------------

    # ============================
    #     Preview Command Logic
    #   (Builder/Streamer/Recorder)
    # ============================
    def on_generate_command(self):
        """Preview commands built by core, using current controls (not table rows)."""
        mode = self._get_stream_mode()
        factory_root = Path(self.config.get("FactoryLocation") or "/opt/FreeFactory/Factories")
        commands = []

        def load_preview_factory(name):
            name = (name or "").strip()
            if not name:
                raise ValueError("Please select a factory first.")
            data = self.core.load_factory(factory_root / name)
            if not data:
                raise ValueError(f"Could not load factory: {factory_root / name}")
            return data

        try:
            if self._loaded_factory_internal:
                commands.append(("Internal Factory", run_factory(self._loaded_factory_name, factory_dir=factory_root, dry_run=True)))
                mode = "Internal"
            if mode in ("Stream", "Record+Stream"):
                stream_factory_name = self.streamFactorySelect.currentText().strip()
                stream_factory = load_preview_factory(stream_factory_name)

                base_url = self.streamRTMPUrl.text().strip().rstrip("/")
                stream_key = self.streamKey.text().strip()
                output_url = f"{base_url}/{stream_key}" if stream_key else base_url
                if not output_url:
                    raise ValueError("Please enter a streaming destination URL.")

                if (hasattr(self, "streamAuthMode") and
                        self.streamAuthMode.currentText().strip() == "url"):
                    username = self.streamUsername.text().strip()
                    password = self.streamPassword.text().strip()
                    if username and password and "@" not in output_url.split("://", 1)[-1]:
                        scheme, rest = (output_url.split("://", 1) if "://" in output_url
                                        else ("rtmp", output_url))
                        output_url = f"{scheme}://{username}:{password}@{rest}"

                def current_input(widget):
                    return (widget.currentText() if hasattr(widget, "currentText")
                            else widget.text()).strip()

                stream_cmd = self.core.build_streaming_command(
                    stream_factory,
                    video_input=current_input(self.streamInputVideo),
                    audio_input=current_input(self.streamInputAudio),
                    video_input_format=self.ForceFormatInputVideo.currentText().strip().lower(),
                    audio_input_format=self.ForceFormatInputAudio.currentText().strip().lower(),
                    output_url=output_url,
                    re_for_file_inputs=self.checkReadFilesRealTime.isChecked(),
                )
                commands.append(("Streaming", stream_cmd))

            if mode in ("Record", "Record+Stream"):
                record_factory_name = self.FactoryFilename.text().strip()
                record_factory = load_preview_factory(record_factory_name)
                video_input = (self.RecordInput.text().strip() if hasattr(self, "RecordInput") else "") or ":0.0+0,0"
                record_cmd = self.core.build_recording_command(
                    record_factory,
                    video_input=video_input,
                    audio_input="",
                    video_input_format="x11grab" if video_input.startswith(":") else "file",
                    audio_input_format="",
                    output_path=str(self._resolve_record_output_path()),
                    re_for_file_inputs=self.checkReadFilesRealTime.isChecked(),
                )
                commands.append(("Recording", record_cmd))

            if mode == "Off":
                factory = load_preview_factory(self.FactoryFilename.text().strip())
                runtime_factory = self._with_runtime_analysis_flags(factory)
                commands.append(("Conversion", self.core.build_ffmpeg_command(
                    Path("input.filename"), runtime_factory, preview=True)))

        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Command Preview", str(exc))
            return

        if len(commands) == 1:
            preview = shlex.join(commands[0][1])
        else:
            preview = "\n\n".join(f"# {label}\n{shlex.join(cmd)}" for label, cmd in commands)
        self.PreviewCommandLine.setPlainText(preview) if hasattr(
            self.PreviewCommandLine, "setPlainText") else self.PreviewCommandLine.setText(preview)


    # This picks up the UI settings in realtime (not from the Factory), mostly just for Report check boxes for now.    
    def _with_runtime_analysis_flags(self, factory_data):
        runtime_factory = dict(factory_data)

        if hasattr(self, "checkShowAudioAnalysisReport"):
            runtime_factory["SHOWAUDIOANALYSISREPORT"] = (
                self.checkShowAudioAnalysisReport.isChecked()
            )

        if hasattr(self, "checkShowVideoAnalysisReport"):
            runtime_factory["SHOWVIDEOANALYSISREPORT"] = (
                self.checkShowVideoAnalysisReport.isChecked()
            )

        return runtime_factory        
        
        
        
        
        
        
        
        
        
        
        
        

    # ============================
    #     Menu Support
    # ============================
    def show_about(self):
        dialog = AboutDialog(self)
        dialog.exec()

    def show_about_dialog_existing(self):
        dialog = AboutDialog(self)
        dialog.exec()
        
    def show_license(self):
        license_path = Path(__file__).parent.parent / "license.txt"
        if license_path.exists():
            with open(license_path, "r") as f:
                license_text = f.read()
        else:
            license_text = "License file not found."

        dialog = LicenseDialog(license_text, self)
        dialog.exec()

    def show_about_ffmpeg(self):
        try:
            ffmpeg_path = self.PathtoFFmpegGlobal.text().strip() or "ffmpeg"

            if os.path.isdir(ffmpeg_path):
                ffmpeg_path = os.path.join(ffmpeg_path, "ffmpeg")

            result = subprocess.run(
                [ffmpeg_path, "-version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                check=True
            )
            version_info = result.stdout

        except Exception as e:
            version_info = f"Failed to retrieve FFmpeg info:\n{str(e)}"

        dialog = QDialog(self)
        dialog.setWindowTitle("About FFmpeg")
        dialog.setMinimumSize(700, 500)

        layout = QVBoxLayout(dialog)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)

        # Use the corrected logo path
        logo_path = Path("/opt/FreeFactory/Pics/ffmpeg.png")
        logo_tag = ""
        if logo_path.exists():
            logo_tag = f"<img src='file://{logo_path.as_posix()}' height='32' style='vertical-align:middle;'/> "

        # Wrap long preformatted lines using CSS
        browser.setHtml(f"""
            <h3>{logo_tag}FFmpeg</h3>
            <p>FFmpeg is a complete, cross-platform solution to record, convert, and stream audio and video.
            It includes libavcodec — the leading audio/video codec library.</p>
            <p>FFmpeg is free software licensed under the LGPL or GPL. Visit
            <a href='http://ffmpeg.org'>http://ffmpeg.org</a> for more information.</p>
            <hr>
            <div style="white-space: pre-wrap; font-family: monospace;">
    {version_info}
            </div>
        """)

        layout.addWidget(browser)

        close_btn = QPushButton("OK")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

        dialog.setLayout(layout)
        dialog.exec()

    def open_ffmpeg_help_dialog(self, title, args):
        """Open FFmpeg Help dialog with the configured ffmpeg binary."""
        # import os, shutil
        # from ffmpeghelp import FFmpegHelpDialog

        ffmpeg_path = (self.PathtoFFmpegGlobal.text() or "").strip() or "ffmpeg"
        if os.path.isdir(ffmpeg_path):
            ffmpeg_path = os.path.join(ffmpeg_path, "ffmpeg")
        ffmpeg_path = shutil.which(ffmpeg_path) or ffmpeg_path

        self._ffmpeg_help_dialog = FFmpegHelpDialog(title, args, self, ffmpeg_path=ffmpeg_path)
        self._ffmpeg_help_dialog.show()
        
    def show_decklink_info(self):
        ffmpeg = (self.PathtoFFmpegGlobal.text() or "").strip() or "ffmpeg"
        if os.path.isdir(ffmpeg):
            ffmpeg = os.path.join(ffmpeg, "ffmpeg")
        ffmpeg = shutil.which(ffmpeg) or ffmpeg

        lines = [f"FFmpeg: {ffmpeg}", ""]

        try:
            devices = self.core.get_decklink_devices(ffmpeg)
            lines.extend([f"Detected DeckLink output devices: {len(devices)}", ""])

            for device, name in devices:
                lines.extend([name, f"Device ID: {device}", ""])

                try:
                    modes = self.core.get_decklink_formats(ffmpeg, device)
                    for code, size, rate, detail in modes:
                        lines.append(f"  {code:<5} {size:<11} {rate:>12} fps{detail}")
                except Exception as exc:
                    lines.append(str(exc))

                lines.append("")

        except Exception as exc:
            lines.append(str(exc))

        self._ffmpeg_help_dialog = FFmpegHelpDialog(
            "DeckLink Hardware", [], self,
            ffmpeg_path=ffmpeg,
            output_text="\n".join(lines)
        )
        self._ffmpeg_help_dialog.show()


    def open_manual(self):
        # Replace with actual PDF/manual path
        QDesktopServices.openUrl(QUrl.fromLocalFile("/opt/FreeFactory/docs/FreeFactoryQT-Documentation.pdf"))

    def launch_factory_tools(self):
        import sys
        from pathlib import Path
        import subprocess

        try:
            # Explicit path to FactoryTools.py
            factorytools_path = Path("/opt/FreeFactory/bin/FactoryTools.py")

            if not factorytools_path.exists():
                raise FileNotFoundError(f"{factorytools_path} does not exist")

            # Log path for debugging
            log_path = Path("/tmp/factorytools.log")

            with open(log_path, "w") as log_file:
                subprocess.Popen(
                    [sys.executable, str(factorytools_path)],
                    stdout=log_file,
                    stderr=log_file,
                    cwd=str(factorytools_path.parent)
                )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Launch Error",
                f"Could not launch FactoryTools:\n{str(e)}"
            )


    # ============================
    #     Tool Tips for Inner Tabs
    # ============================
    def _wire_tab_tooltips(self):
        # Main tabs
        main = self.tabWidgetMain          # e.g., the QTabWidget with Video | Video Advanced | Audio
        main.setTabToolTip(main.indexOf(self.tabVideo),         "Primary video encoding settings and subtitle options.")
        main.setTabToolTip(main.indexOf(self.tabVideoAdvanced), "Detailed video controls for GOP, color, standards, and quantizer.")
        main.setTabToolTip(main.indexOf(self.tabAudio),         "Audio encoding settings and filter options.")
        main.setTabToolTip(main.indexOf(self.tabSubtitles),     "Subtitle options.")

        # Video Advanced subtabs
        adv = self.tabWidgetVideoAdvanced  # the inner QTabWidget
        adv.setTabToolTip(adv.indexOf(self.tabGopFrame),        "Set GOP length, B-frames, and frame strategy options.")
        adv.setTabToolTip(adv.indexOf(self.tabColorHDR),        "Choose colorspace, range, primaries, and HDR parameters.")
        adv.setTabToolTip(adv.indexOf(self.tabStandardsFields), "Control scan type, field order, and signal standards.")
        adv.setTabToolTip(adv.indexOf(self.tabFlagsBuilder),       "Create flags options for both -flags and -flags2.")



    def _refresh_video_presets(self, *_):
        """Populate/ghost VideoPreset and add helpful tooltips."""
        codec = self.VideoCodec.currentText().strip()
        values, default, labels = get_presets_for(codec)

        self.VideoPreset.blockSignals(True)
        self.VideoPreset.clear()

        # 1) Blank/neutral entry (lets user deselect → no -preset flag)
        blank_text = ""  # keep visually blank
        self.VideoPreset.addItem(blank_text, None)
        # Tooltip for blank = "Use encoder default (...)" when we know it
        if default:
            tip = f"Use encoder default ({codec}: {default})"
        else:
            tip = "Use encoder default"
        self.VideoPreset.setItemData(0, tip, Qt.ItemDataRole.ToolTipRole)

        if not values:
            # No presets supported → ghost with a clarifying tooltip on the blank item
            self.VideoPreset.setEnabled(False)
            if hasattr(self, "l_VideoPreset"):
                self.l_VideoPreset.setEnabled(False)
            # Optional: also show '(N/A for this codec)' as the *second* item for clarity
            # idx = self.VideoPreset.count()
            # self.VideoPreset.addItem("(N/A for this codec)", None)
            # self.VideoPreset.setItemData(idx, "This encoder has no native -preset option.", Qt.ItemDataRole.ToolTipRole)
            self.VideoPreset.setCurrentIndex(0)
            self.VideoPreset.blockSignals(False)
            return

        # Presets exist → enable widgets
        self.VideoPreset.setEnabled(True)
        if hasattr(self, "l_VideoPreset"):
            self.l_VideoPreset.setEnabled(True)

        # 2) Real presets with individual tooltips
        for v in values:
            text = labels.get(v, v)  # show friendly label if provided
            self.VideoPreset.addItem(text, v)
            # Lightweight, consistent tooltip scheme:
            # - x264/x265: 'ultrafast … placebo'
            # - NVENC: 'p1..p7 (p1 best quality/slowest, p7 fastest/lowest quality)'
            # - QSV: 'veryfast … veryslow'
            # - SVT-AV1: '0..13 (0 best/slowest, 13 fastest/lowest)'
            if v in ("p1", "p7"):
                t = "p1 = best quality/slowest · p7 = fastest/lowest quality"
            elif v == "ultrafast":
                t = "Fastest, lowest compression efficiency"
            elif v == "placebo":
                t = "Slowest, marginal gains over veryslow"
            elif v == "0":
                t = "Best quality / slowest"
            elif v == "13":
                t = "Fastest / lowest quality"
            else:
                t = f"{text} preset"
            idx = self.VideoPreset.count() - 1
            self.VideoPreset.setItemData(idx, t, Qt.ItemDataRole.ToolTipRole)

        # Default selection = blank (so we omit -preset unless user chooses)
        self.VideoPreset.setCurrentIndex(0)
        self.VideoPreset.blockSignals(False)



    def _refresh_video_profiles(self, *_):
        """Populate/ghost VideoProfile and add helpful tooltips."""
        codec = self.VideoCodec.currentText().strip()
        values, default, labels = get_profiles_for(codec)

        self.VideoProfile.blockSignals(True)
        self.VideoProfile.clear()

        # 1) Blank/neutral entry (lets user deselect → no -profile flag)
        blank_text = ""  # keep visually blank
        self.VideoProfile.addItem(blank_text, None)
        # Tooltip for blank = "Use encoder default (...)" when we know it
        if default:
            tip = f"Use encoder default ({codec}: {default})"
        else:
            tip = "Use encoder default"
        self.VideoProfile.setItemData(0, tip, Qt.ItemDataRole.ToolTipRole)

        if not values:
            # No profiles supported → ghost with a clarifying tooltip on the blank item
            self.VideoProfile.setEnabled(False)
            if hasattr(self, "l_VideoProfile"):
                self.l_VideoProfile.setEnabled(False)

            self.VideoProfile.setCurrentIndex(0)
            self.VideoProfile.blockSignals(False)
            return

        # Presets exist → enable widgets
        self.VideoProfile.setEnabled(True)
        if hasattr(self, "l_VideoProfile"):
            self.l_VideoProfile.setEnabled(True)

        # 2) Real profiles with individual tooltips
        for v in values:
            text = labels.get(v, v)  # show friendly label if provided
            self.VideoProfile.addItem(text, v)
            # Lightweight, consistent tooltip scheme:
            # - x264/x265: 'ultrafast … placebo'
            # - NVENC: 'p1..p7 (p1 best quality/slowest, p7 fastest/lowest quality)'
            # - QSV: 'veryfast … veryslow'
            # - SVT-AV1: '0..13 (0 best/slowest, 13 fastest/lowest)'
            if v in ("p1", "p7"):
                t = "p1 = best quality/slowest · p7 = fastest/lowest quality"
            elif v == "ultrafast":
                t = "Fastest, lowest compression efficiency"
            elif v == "placebo":
                t = "Slowest, marginal gains over veryslow"
            elif v == "0":
                t = "Best quality / slowest"
            elif v == "13":
                t = "Fastest / lowest quality"
            else:
                t = f"{text} profile"
            idx = self.VideoProfile.count() - 1
            self.VideoProfile.setItemData(idx, t, Qt.ItemDataRole.ToolTipRole)

        # Default selection = blank (so we omit -profile unless user chooses)
        self.VideoProfile.setCurrentIndex(0)
        self.VideoProfile.blockSignals(False)


    # ============================
    #     Factory Summary
    # ============================

    def update_factory_summary(self, factory_data):
        parts = []

        factory_type    = (factory_data.get("FACTORYTYPE") or "").strip()
        video_codec     = (factory_data.get("VIDEOCODECS") or "").strip()
        audio_codec     = (factory_data.get("AUDIOCODECS") or "").strip()
        audio_filters   = (factory_data.get("AUDIOFILTERS") or "").strip()
        video_filters   = (factory_data.get("VIDEOFILTERS") or "").strip()
        wrapper         = (factory_data.get("VIDEOWRAPPER") or "").strip().lstrip(".")
        audio_ext       = (factory_data.get("AUDIOFILEEXTENSION") or "").strip().lstrip(".")
        notify_dir      = (factory_data.get("NOTIFYDIRECTORY") or "").strip()
        flags           = (factory_data.get("FLAGS") or "").strip()
        flags2          = (factory_data.get("FLAGS2") or "").strip()
        fflags          = (factory_data.get("FFLAGS") or "").strip()
        movflags        = (factory_data.get("MOVFLAGS") or "").strip()
        mpvflags        = (factory_data.get("MPVFLAGS") or "").strip()
        subs            = (factory_data.get("SUBTITLECODECS") or "").strip()
        manual_inputs   = (factory_data.get("MANUALOPTIONSINPUT") or "").strip()
        manual_outputs  = (factory_data.get("MANUALOPTIONSOUTPUT") or "").strip()
        timing_fields   = (
            "ENCODELENGTH",
            "STARTTIMEOFFSET",
            "STARTTIMEOFFSETINPUT",
        )

        timing_used = any(
            str(factory_data.get(key) or "").strip()
            for key in timing_fields
        )

        # This section checks if any widgets in a given tab are being used, then includes the TAB(s) in the summary.
        gop_framecontrol_fields = (
            "VIDEOFORMAT",
            "BFRAMES",
            "GROUPPICSIZE",
            "FRAMESTRATEGY",
        )

        gop_framecontrol_used = any(
                str(factory_data.get(key) or "").strip()
                for key in gop_framecontrol_fields
        )

        color_hdr_fields = (
            "COLORSPACE",
            "COLORRANGE",
            "COLORTRC",
            "COLORSAMPLELOCATION",
            "COLORPRIMARIES",
        )

        color_hdr_used = any(
                str(factory_data.get(key) or "").strip()
                for key in color_hdr_fields
        )

        standards_checks = (
            "ALTERNATESCAN",
            "NONLINEARQUANT",
            "INTRAVLC",
        )

        standards_fields = (
            "SIGNALSTANDARD",
            "SEQDISPEXT",
            "FIELDORDER",
            "DC",
            "QMIN",
            "QMAX",
            "RCINITOCCUPANCY",
            "BUFSIZE",
        )

        standards_used = (
            any(
                str(factory_data.get(key, "")).strip().lower()
                in ("1", "true", "yes")
                for key in standards_checks
            )
            or
            any(
                str(factory_data.get(key) or "").strip()
                for key in standards_fields
            )
        )
        #Accounts for undefined factory type plus notify dir, if used.
        parts.append(f"[{escape((factory_type or 'undefined').upper())}{'*' if notify_dir else ''}]")

        if video_codec:
            parts.append('<a href="VideoCodec">[Video]</a>')

        if video_filters:
            parts.append(f'<a href="{self._filter_field_name("video")}">[V-Filters]</a>')

        if gop_framecontrol_used:
            parts.append('<a href="tabGopFrame">[GOP/FrameCtl]</a>')

        if color_hdr_used:
            parts.append('<a href="tabColorHDR">[Color/HDR]</a>')

        if standards_used:
            parts.append('<a href="tabStandardsFields">[Standards/Fields]</a>')

        if flags:
            parts.append('<a href="FlagsCollector">[Flags]</a>')

        if flags2:
            parts.append('<a href="Flags2Collector">[Flags2]</a>')

        if fflags:
            parts.append('<a href="FFlagsCollector">[FFlags]</a>')

        if movflags:
            parts.append('<a href="MovFlagsCollector">[MOVFlags]</a>')

        if mpvflags:
            parts.append('<a href="MPVFlagsCollector">[MPVFlags]</a>')

        if audio_codec:
            parts.append('<a href="AudioCodec">[Audio]</a>')

        if audio_filters:
            parts.append(f'<a href="{self._filter_field_name("audio")}">[A-Filters]</a>')

        if subs:
            parts.append('<a href="SubtitleCodecs">[Subtitles]</a>')

        if manual_inputs:
            parts.append('<a href="ManualOptionsInput">[Manual-In]</a>')

        if manual_outputs:
            parts.append('<a href="ManualOptionsOutput">[Manual-Out]</a>')

        if timing_used:
            parts.append('<a href="EncodeLength">[Timing]</a>')

        ext = wrapper or audio_ext
        if ext:
            parts.append(f"[{escape(ext)}]")

        self.FactorySummary.setText(" ".join(parts) if parts else "[No active factory summary]")

    def navigate_factory_summary(self, target_name):
        # Resolve the target and discover its enclosing tab pages dynamically.
        target = self._w(target_name)
        if target is None:
            return

        tabs = []
        page = target
        while page is not None:
            parent = page.parentWidget()
            if parent is None:
                break
            tab_widget = parent if isinstance(parent, QTabWidget) else parent.parentWidget()
            if isinstance(tab_widget, QTabWidget) and tab_widget.indexOf(page) >= 0:
                tabs.append((tab_widget, page))
            page = parent

        # Select outer tabs first, then the nested tabs.
        for tab_widget, tab_page in reversed(tabs):
            tab_widget.setCurrentWidget(tab_page)

        if target.isEnabled() and target.isVisible():
            target.setFocus(Qt.FocusReason.OtherFocusReason)

    # End Factory Summary





    # ============================
    #     End __init__ Stub
    # ============================


# ============================
#     End Main Application Stub
# ============================






# ============================
#         Entry Point
# ============================
if __name__ == "__main__":
    import sys, signal, subprocess, atexit
    from PyQt6.QtWidgets import QApplication

    # Let Ctrl+C kill the app cleanly
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    # TTY saver/restorer so you don't have to type `reset` after exit
    _TTY_STATE = None
    if sys.stdout.isatty():
        try:
            _TTY_STATE = subprocess.check_output(["stty", "-g"]).strip().decode()
        except Exception:
            _TTY_STATE = None

        def _restore_tty_state():
            try:
                if _TTY_STATE:
                    subprocess.run(["stty", _TTY_STATE], check=False)
                else:
                    subprocess.run(["stty", "sane"], check=False)
                # reset attrs, show cursor, re-enable wrap
                sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?7h")
                sys.stdout.flush()
            except Exception:
                pass

        atexit.register(_restore_tty_state)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = FreeFactoryApp()  # <-- your QMainWindow subclass
    window.show()
    sys.exit(app.exec())
