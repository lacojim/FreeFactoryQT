# core.py
# 
#############################################################################
#               This code is licensed under the GPLv3
#    The following terms apply to all files associated with the software
#    unless explicitly disclaimed in individual files or parts of files.
#
#                          Free Factory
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

import os
import subprocess
import shlex
from pathlib import Path
from PyQt6.QtCore import QObject, pyqtSignal, QThread, QProcess
import re, shutil
from datetime import datetime, timezone
from fractions import Fraction
from factory_variables import substitute_factory_variables



#=======For Drop Queue
class FFmpegWorker(QThread):
    result = pyqtSignal(int, str, str)  # returncode, stdout, stderr

    def __init__(self, cmd, report_path=None):
        super().__init__()
        self.cmd = cmd
        self.report_path = report_path
        self.error = None

    def run(self):
        process = subprocess.run(self.cmd, capture_output=True, text=True)

        if self.report_path:
            try:
                report_text = ""
                if process.stdout:
                    report_text += process.stdout
                if process.stderr:
                    report_text += process.stderr

                Path(self.report_path).write_text(report_text, encoding="utf-8")
            except Exception as e:
                process.stderr += f"\n⚠️ Could not write report file: {e}\n"

        self.result.emit(process.returncode, process.stdout, process.stderr)


#=======For Drop Zone (Main Tab FFmpegWorkerZone)
class FFmpegWorkerZone(QObject):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, cmd, report_path=None):
        super().__init__()
        self.cmd = cmd
        self.report_path = report_path

    def run(self):
        try:
            process = subprocess.run(self.cmd, capture_output=True, text=True)

            if self.report_path:
                try:
                    report_text = ""
                    if process.stdout:
                        report_text += process.stdout
                    if process.stderr:
                        report_text += process.stderr

                    Path(self.report_path).write_text(report_text, encoding="utf-8")
                except Exception as e:
                    process.stderr += f"\n⚠️ Could not write report file: {e}\n"

            if process.returncode == 0:
                if self.report_path:
                    self.finished.emit(f"✅ Analysis complete.\n📄 Report saved: {self.report_path}")
                else:
                    self.finished.emit("✅ Conversion complete.")
            else:
                self.error.emit(f"❌ Error:\n{process.stderr}")

        except Exception as e:
            self.error.emit(f"⚠️ Exception: {str(e)}")
            
#========StreamWorker for Streaming Tab
class StreamWorker(QThread):
    output = pyqtSignal(str)
    finished = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, cmd):
        super().__init__()
        self.cmd = cmd
        self.process = None
        self._stop_requested = False

    def run(self):
        try:
            self.process = subprocess.Popen(
                self.cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )

            for line in self.process.stdout:
                if self._stop_requested:
                    break
                self.output.emit(line.strip())

            self.process.wait()
            self.finished.emit()
        except Exception as e:
            self.error.emit(str(e))

    def stop(self):
        self._stop_requested = True
        if self.process:
            self.process.terminate()


class FreeFactoryCore:
    def __init__(self, config):
        self.factory_dir = Path(config.get("FactoryLocation"))
       #self.factory_dir = Path("/opt/FreeFactory/Factories") # Replaced by line above.
        self.factory_files = []
        self.active_factory = None
        self.output_directory = Path.home() / "FreeFactory-Output"
        self.command_line = ""

        self.init_variables()
        
        
    def parse_factory_file(self, lines):
        data = {}
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                data[key.strip().upper()] = value.strip()
        return data    

    def init_variables(self):
        self.factory_dir.mkdir(parents=True, exist_ok=True)
        self.output_directory.mkdir(exist_ok=True)
        self.factory_files = list(self.factory_dir.glob("*"))
       
    def reload_factory_files(self):
            self.factory_files = list(self.factory_dir.glob("*"))        

    def save_factory_file(self, filename, content):
        path = self.factory_dir / filename
        with open(path, "w") as f:
            f.write(content)
        if path not in self.factory_files:
            self.factory_files.append(path)

    def delete_factory_file(self, filename):
        path = self.factory_dir / filename
        if path.exists():
            path.unlink()
            self.factory_files.remove(path)
        
        
    def view_command_line(self, input_file, options):
        # Construct an ffmpeg command or similar based on options
        output_file = self.output_directory / f"converted_{input_file.name}"
        cmd = [
            "ffmpeg",
            "-i", str(input_file),
            *options,
            str(output_file)
        ]
        self.command_line = " ".join(cmd)
        return self.command_line

    def run_command(self):
        if self.command_line:
            subprocess.run(self.command_line, shell=True)
        else:
            raise RuntimeError("No command line to run.")
        
        pass
    
    
    def load_factory(self, factory_path):
        #print(f"[DEBUG] Attempting to load factory: {factory_path}")
        if not factory_path.exists():
            print("[DEBUG] Factory file does not exist.")
            return None

        try:
            with open(factory_path, "r") as f:
                lines = f.readlines()

            factory_data = {}
            for line in lines:
                if "=" in line:
                    key, value = line.strip().split("=", 1)
                    factory_data[key.strip().upper()] = value.strip()
                #else:
                #    print(f"[DEBUG] Skipping invalid line (no '='): {line.strip()}")

            #print(f"[DEBUG] Loaded factory: {factory_data}")
            return factory_data
        except Exception as e:
            print(f"[DEBUG] Exception occurred while reading factory: {e}")
            return None
        
    # Get Analysis Report    
    def get_analysis_report_path(self, input_path, factory_data):
        input_path = Path(input_path)

        output_dir = factory_data.get("OUTPUTDIRECTORY") or "."
        output_dir = Path(output_dir)

        analyze_audio = self._truthy(factory_data.get("ANALYZEAUDIO", "False"))
        analyze_video = self._truthy(factory_data.get("ANALYZEVIDEO", "False"))

        show_audio_report = self._truthy(factory_data.get("SHOWAUDIOANALYSISREPORT", "False"))
        show_video_report = self._truthy(factory_data.get("SHOWVIDEOANALYSISREPORT", "False"))

        audio_analysis = (factory_data.get("AUDIOANALYSISTYPE") or "").strip().lower()
        video_analysis = (factory_data.get("VIDEOANALYSISTYPE") or "").strip().lower()

        if analyze_audio and show_audio_report:
            suffix = audio_analysis or "audio"
            return output_dir / f"{input_path.stem}_{suffix}_audio_report.txt"

        if analyze_video and show_video_report:
            suffix = video_analysis or "video"
            return output_dir / f"{input_path.stem}_{suffix}_video_report.txt"

        return None        


    @staticmethod
    def _truthy(v) -> bool:
        return str(v).strip().lower() in {"1", "true", "yes", "on"}


# Two LoudNorm Helpers
    @staticmethod
    def _extract_loudnorm_json(text: str) -> dict | None:
        """
        Extract the JSON object printed by FFmpeg's loudnorm filter.
        FFmpeg writes loudnorm output to stderr.
        """
        import json
        import re

        if not text:
            return None

        matches = re.findall(r"\{[\s\S]*?\}", text)
        for block in reversed(matches):
            try:
                data = json.loads(block)
                if "input_i" in data and "input_tp" in data:
                    return data
            except Exception:
                pass

        return None


    @staticmethod
    def _parse_loudnorm_targets(filter_text: str) -> dict:
        """
        Parse target values from a loudnorm filter string.
        Example:
        loudnorm=I=-16:TP=-1.5:LRA=11
        """
        targets = {
            "I": "-16",
            "TP": "-1.5",
            "LRA": "11",
        }

        if not filter_text or not filter_text.startswith("loudnorm"):
            return targets

        _, _, options = filter_text.partition("=")

        for part in options.split(":"):
            if "=" not in part:
                continue
            key, value = part.split("=", 1)
            key = key.strip()
            value = value.strip()

            if key in targets:
                targets[key] = value

        return targets
# END Reports Helpers

# Build LoudNorm Second Pass Filter
    @staticmethod
    def _build_loudnorm_second_pass_filter(original_filter: str, measured: dict) -> str:
        """
        Build a second-pass loudnorm filter using measured values from the
        first-pass loudnorm analysis.
        """
        targets = FreeFactoryCore._parse_loudnorm_targets(original_filter)

        return (
            f"loudnorm="
            f"I={targets['I']}:"
            f"TP={targets['TP']}:"
            f"LRA={targets['LRA']}:"
            f"measured_I={measured['input_i']}:"
            f"measured_TP={measured['input_tp']}:"
            f"measured_LRA={measured['input_lra']}:"
            f"measured_thresh={measured['input_thresh']}:"
            f"offset={measured['target_offset']}:"
            f"linear=true:"
            f"print_format=summary"
        )

# END Build LoudNorm Second Pass

# Run the LoudNorm Analysis
    def _run_loudnorm_analysis(self, input_path, original_filter):
        """
        Run a temporary first-pass loudnorm analysis and return the parsed JSON.
        """

        import subprocess

        analysis_filter = original_filter

        if "print_format=" not in analysis_filter:
            analysis_filter += ":print_format=json"

        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-y",
            "-i", str(input_path),
            "-vn",
            "-af", analysis_filter,
            "-f", "null",
            "-"
        ]

        process = subprocess.run(
            cmd,
            capture_output=True,
            text=True
        )

        stderr_text = process.stderr or ""

        measured = self._extract_loudnorm_json(stderr_text)

        if not measured:
            raise RuntimeError(
                "Could not extract loudnorm analysis JSON from FFmpeg output."
            )
        return measured

        print(
            f"[LOUDNORM RENDER] "
            f"Applying correction: "
            f"{input_i} LUFS -> {target_i} LUFS"
        )
# END Run the LoudNorm Analysis


    # ===============================
    #       FFplay Playback Function
    # ===============================
    #def play_file(self, input_path, mode="Normal"):

    def play_file(self, input_path, mode="Normal"):
        return self.play_source(["-i", str(input_path)], mode)


    def build_internal_input_args(self, factory_data, factory_name):
        data = substitute_factory_variables(
            factory_data,
            factory_name=factory_name,
            input_path=None
        )

        manual_input = (data.get("MANUALOPTIONSINPUT") or "").strip()

        if not manual_input:
            raise ValueError("Internal Factory has no input options.")

        return shlex.split(manual_input)


    def build_ffplay_args(self, input_args, mode="Normal"):

        video_filters = {
            "Waveform": "waveform",
            "Vectorscope": "vectorscope=mode=color2",
            "Histogram": "histogram",

            "Broadcast Mon": (
                "scale=960:540,setsar=1,split=3[v][w][s];"
                "[w]waveform=graticule=green:scale=ire:intensity=0.8,"
                "scale=480:240,"
                "format=yuv420p,setsar=1[wave];"
                "[s]format=yuv444p,"
                "vectorscope=mode=color2:graticule=color:colorspace=709:intensity=0.8,"
                "scale=240:240,format=yuv420p,setsar=1,"
                "pad=480:240:120:0[vec];"
                "[wave][vec]hstack[scopes];"
                "[v]format=yuv420p[vid];"
                "[vid][scopes]vstack"
            ),
        }

        args = [
            "-hide_banner",
            "-autoexit",
            "-x", "960",
        ]

        # Include normal playback in available filter graphs
        playback_modes = {"Normal": "null", **video_filters}

        # Selected mode plays first
        if mode not in playback_modes:
            mode = "Normal"

        args.extend(["-vf", playback_modes[mode]])

        # Remaining modes accessible with the W key
        for name, filter_graph in playback_modes.items():
            if name != mode:
                args.extend(["-vf", filter_graph])

            # Audio visualization requires a video output.
            # See limitation below.

        args.extend(input_args)

        return args

    def play_source(self, input_args, mode="Normal"):
        return QProcess.startDetached("ffplay", self.build_ffplay_args(input_args, mode))

    def build_internal_live_command(self, factory_data, factory_name, *, pixel_format="yuv420p"):
        """Build a single uncompressed NUT output without modifying the Factory."""
        if str(factory_data.get("FACTORYTYPE", "")).strip().lower() != "internal":
            raise ValueError("Live playback requires an Internal Factory.")
        if self._truthy(factory_data.get("MULTIOUTPUT")):
            raise ValueError("Live playback does not support Multi-Output Factories.")
        if any(self._truthy(factory_data.get(key)) for key in ("ANALYZEAUDIO", "ANALYZEVIDEO")):
            raise ValueError("Live playback does not support analysis mode.")
        return self.build_ffmpeg_command(None, factory_data, factory_name=factory_name,
                                         live_nut=True, live_pixel_format=pixel_format)

    

    # ============================
    #      DeckLink Live Output
    # ============================
    @staticmethod
    def _decklink_query(ffmpeg, args):
        result = subprocess.run([ffmpeg, "-hide_banner", *args],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", timeout=8)
        return result.stdout

    def get_decklink_devices(self, ffmpeg):
        """Return available DeckLink output devices."""
        supported = self._decklink_query(ffmpeg, ["-devices"])

        if "Devices:" not in supported:
            raise ValueError(
                "Unable to query FFmpeg devices.\n" + supported[-1500:].strip()
            )

        if not re.search(r"(?m)^[ \t]*[D.]?E[ \t]+decklink(?:[ \t]|$)", supported):
            raise ValueError(
                "The configured FFmpeg build does not support DeckLink output.\n\n"
                "A DeckLink-enabled FFmpeg build is required, even if "
                "Blackmagic hardware is installed.\n\n"
                "See the FreeFactoryQt GitHub documentation for build instructions."
            )

        output = self._decklink_query(ffmpeg, ["-sinks", "decklink"])
        devices = re.findall(
            r"(?m)^[ \t]*\*?[ \t]*(\S[^\n]*?)[ \t]+\[([^\]\n]+)\][ \t]*(?:\([^\n]*\))?[ \t]*$",
            output
        )

        if not devices:
            raise ValueError(
                "FFmpeg supports DeckLink output, but no output devices were detected.\n\n"
                "Check the hardware installation and Blackmagic drivers.\n\n"
                + output[-1500:].strip()
            )

        return devices

    def get_decklink_formats(self, ffmpeg, device):
        """Query supported modes; a dummy video stream is needed for output discovery."""
        output = self._decklink_query(ffmpeg, [
            "-nostdin", "-f", "lavfi", "-i", "color=s=16x16:r=25",
            "-frames:v", "1", "-c:v", "wrapped_avframe", "-pix_fmt", "uyvy422",
            "-f", "decklink", "-list_formats", "1", device
        ])
        modes = re.findall(r"(?m)^\s*(?:\[[^\n]+?\]\s*)?(\S{3,4})\s+(\d+x\d+)\s+at\s+(\d+/\d+)\s+fps([^\n]*)", output)
        if not modes:
            raise ValueError("Unable to query DeckLink output formats.\n" + output[-1500:].strip())
        return modes

    def build_decklink_output_command(self, factory_data, ffmpeg, device):
        """Build the NUT consumer using a supported DeckLink mode."""
        if self._truthy(factory_data.get("DISABLEVIDEO")):
            raise ValueError("DeckLink output requires video.")

        size = (factory_data.get("VIDEOSIZE") or "").strip().lower()
        rate = (factory_data.get("VIDEOFRAMERATE") or "").strip()

        try:
            fps = Fraction(rate)
            if fps <= 0 or not self._looks_wh(size):
                raise ValueError
        except (ValueError, ZeroDivisionError):
            raise ValueError("Set Video Size and Frame Rate before using DeckLink.")

        field_order = (factory_data.get("FIELDORDER") or "").strip().lower()
        field_order = {
            "": "progressive",
            "unknown": "progressive",
            "tb": "tt",
            "bt": "bb",
        }.get(field_order, field_order)

        if field_order not in ("progressive", "tt", "bb"):
            raise ValueError("Unsupported DeckLink field order.")

        modes = self.get_decklink_formats(ffmpeg, device)

        for code, mode_size, exact_rate, detail in modes:
            detail = detail.lower()

            if field_order == "tt":
                scan_matches = "upper field first" in detail
            elif field_order == "bb":
                scan_matches = "lower field first" in detail
            else:
                scan_matches = "interlaced" not in detail

            if (scan_matches and mode_size == size
                    and abs(Fraction(exact_rate) - fps) <= Fraction(1, 2000)):
                break
        else:
            available = "\n".join(
                f"{sz} at {fr} fps ({c}){d}" for c, sz, fr, d in modes
            )
            raise ValueError(
                f"{size} at {rate} fps ({field_order}) is not an available "
                f"DeckLink mode.\n\nSupported formats:\n{available}"
            )

        channels = (factory_data.get("AUDIOCHANNELS") or "").strip()
        if channels in ("", "1", "2") or self._truthy(factory_data.get("DISABLEAUDIO")):
            channels = "2"
        elif channels not in ("8", "16"):
            raise ValueError("DeckLink audio requires 2, 8 or 16 channels (mono is converted to stereo).")

        field_filter = {
            "tt": ["-vf", "setfield=tff"],
            "bb": ["-vf", "setfield=bff"],
        }.get(field_order, [])

        return [ffmpeg, "-hide_banner", "-nostdin", "-f", "nut", "-i", "pipe:0",
                "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn",
                *field_filter,
                "-c:v", "wrapped_avframe", "-pix_fmt", "uyvy422",
                "-r", exact_rate, "-field_order", field_order,
                "-c:a", "pcm_s16le", "-ar", "48000", "-ac", channels,
                "-f", "decklink", device]


# This builds the ffmpeg command via cmd. 
    def build_ffmpeg_command(self, input_path, factory_data, preview=False, *, factory_name=None, live_nut=False, live_pixel_format="yuv420p"):
        import shlex
        from pathlib import Path
        factory_data = substitute_factory_variables(
            factory_data,
            factory_name=factory_name,
            input_path=input_path
        )
        
        output_dir          = factory_data.get("OUTPUTDIRECTORY") or "."
        wrapper             = factory_data.get("VIDEOWRAPPER", "").strip().lstrip(".")
        audio_ext           = factory_data.get("AUDIOFILEEXTENSION", "").strip().lstrip(".")
        ext                 = wrapper or audio_ext or "out"

        internal = str(factory_data.get("FACTORYTYPE", "")).strip().lower() == "internal"
        if internal:
            if input_path is not None and not preview:
                raise ValueError("Internal factories do not accept an external input file")
            if not factory_name and not preview:
                raise ValueError("Internal factories require a factory name")
            input_stem = factory_name or "output"
        else:
            input_stem = Path(input_path).stem
        if preview:
            output_filename = f"output.{ext}"
        else:
            output_filename = f"{input_stem}.{ext}"

        output_path         = Path(output_dir) / output_filename

        video_codec         = factory_data.get("VIDEOCODECS", "").strip()
        video_flags         = factory_data.get("FLAGS", "").strip()
        video_flags2        = factory_data.get("FLAGS2", "").strip()
        video_fflags        = factory_data.get("FFLAGS", "").strip()
        video_movflags      = factory_data.get("MOVFLAGS", "").strip()
        video_mpvflags      = factory_data.get("MPVFLAGS", "").strip()
        video_bitrate       = factory_data.get("VIDEOBITRATE", "").strip()
        video_framerate     = factory_data.get("VIDEOFRAMERATE", "").strip()
        video_framerate_cfr = factory_data.get("FRAMERATECFR", "").strip()                  #CHECK
        video_profile       = factory_data.get("VIDEOPROFILE", "").strip()
        video_profile_level = factory_data.get("VIDEOPROFILELEVEL", "").strip()
        video_tags          = factory_data.get("VIDEOTAGS", "").strip()
        video_crf           = factory_data.get("VIDEOCRF", "").strip()
        audio_tags          = factory_data.get("AUDIOTAGS", "").strip()
        size                = factory_data.get("VIDEOSIZE", "").strip()
        video_preset        = factory_data.get("VIDEOPRESET", "").strip()
        subtitle            = factory_data.get("SUBTITLECODECS", "").strip()
        removea53cc         = factory_data.get("REMOVEA53CC", "").strip()
        audio_codec         = factory_data.get("AUDIOCODECS", "").strip()
        audio_bitrate       = factory_data.get("AUDIOBITRATE", "").strip()
        sample_rate         = factory_data.get("AUDIOSAMPLERATE", "").strip()
        audio_channels      = factory_data.get("AUDIOCHANNELS", "").strip()
        manual_output       = factory_data.get("MANUALOPTIONSOUTPUT", "").strip()
        manual_input        = factory_data.get("MANUALOPTIONSINPUT", "").strip()
        bframes             = factory_data.get("BFRAMES", "").strip()
        frame_strategy      = factory_data.get("FRAMESTRATEGY", "").strip()
        gop_size            = factory_data.get("GROUPPICSIZE", "").strip()
        video_format        = factory_data.get("VIDEOFORMAT", "").strip()
        pix_format          = factory_data.get("VIDEOPIXFORMAT", "").strip()
        video_aspect        = factory_data.get("ASPECT", "").strip()
        start_offset        = factory_data.get("STARTTIMEOFFSET", "").strip()
        start_offset_input  = factory_data.get("STARTTIMEOFFSETINPUT", "").strip()
        encode_length       = factory_data.get("ENCODELENGTH", "").strip()
        multi               = self._truthy(factory_data.get("MULTIOUTPUT", "False"))
        force_format        = factory_data.get("FORCEFORMAT", "").strip()
        video_stream_id     = factory_data.get("VIDEOSTREAMID", "").strip()
        audio_stream_id     = factory_data.get("AUDIOSTREAMID", "").strip()
        subs_stream_id      = factory_data.get("SUBTITLESTREAMID", "").strip()
        vf                  = (factory_data.get("VIDEOFILTERS")  or "").strip()
        af                  = (factory_data.get("AUDIOFILTERS")  or "").strip()
        """# DEBUG REPORTs FIRST AND SECOND PASSES
        print("DEBUG loudnorm targets:", self._parse_loudnorm_targets(af))
        report_text = Path("/video/Rich_Lopez_loudnorm_audio_report.txt").read_text()
        print("DEBUG loudnorm json:", self._extract_loudnorm_json(report_text))
        print(
            "DEBUG second pass filter:",
            self._build_loudnorm_second_pass_filter(af, self._extract_loudnorm_json(report_text))
        )
        measured = self._run_loudnorm_analysis(
            input_path,
            af
        )

        print("DEBUG measured:", measured)

        second_pass = self._build_loudnorm_second_pass_filter(
            af,
            measured
        )

        print("DEBUG second pass:", second_pass)        
        # END DEBUG"""
        
        #A/V Analysis
        analyze_audio       = self._truthy(factory_data.get("ANALYZEAUDIO", "False"))
        audio_analysis      = (factory_data.get("AUDIOANALYSISTYPE") or "").strip().lower()
        analyze_video       = self._truthy(factory_data.get("ANALYZEVIDEO", "False"))
        video_analysis      = (factory_data.get("VIDEOANALYSISTYPE") or "").strip().lower()
        show_audio_report   = self._truthy(factory_data.get("SHOWAUDIOANALYSISREPORT", "False"))
        show_video_report   = self._truthy(factory_data.get("SHOWVIDEOANALYSISREPORT", "False"))
        
        disablevideo        = (factory_data.get("DISABLEVIDEO")  or "").strip()
        disableaudio        = (factory_data.get("DISABLEAUDIO")  or "").strip()
        disablesubs         = (factory_data.get("DISABLESUBS")  or "").strip()
        disabledata         = (factory_data.get("DISABLEDATA")  or "").strip()
        
        # Video Advanced Options
        adv_colorspace      = (factory_data.get("COLORSPACE")  or "").strip()
        adv_colorrange      = (factory_data.get("COLORRANGE")  or "").strip()
        adv_colortrc        = (factory_data.get("COLORTRC")  or "").strip()
        adv_samplelocation  = (factory_data.get("COLORSAMPLELOCATION")  or "").strip()
        adv_colorprimarties = (factory_data.get("COLORPRIMARIES")  or "").strip()
        adv_altscan         = (factory_data.get("ALTERNATESCAN")  or "").strip()            #CHECK
        adv_nonlinearquant  = (factory_data.get("NONLINEARQUANT")  or "").strip()           #CHECK
        adv_signalstd       = (factory_data.get("SIGNALSTANDARD")  or "").strip()
        adv_seqdispext      = (factory_data.get("SEQDISPEXT")  or "").strip()
        adv_fieldorder      = (factory_data.get("FIELDORDER")  or "").strip()
        adv_intravlc        = (factory_data.get("INTRAVLC")  or "").strip()        
        adv_idc             = (factory_data.get("DC")  or "").strip()
        adv_qmin            = (factory_data.get("QMIN")  or "").strip()
        adv_qmax            = (factory_data.get("QMAX")  or "").strip()
        adv_rcinitoccup     = (factory_data.get("RCINITOCCUPANCY")  or "").strip()
        adv_bufsize         = (factory_data.get("BUFSIZE")  or "").strip()
        tc_mode             = (factory_data.get("TIMECODEMODE") or "").strip()
        tc_start            = (factory_data.get("TIMECODESTART") or "").strip()
        tc_gop              = (factory_data.get("TIMECODEGOP") or "").strip()
        

        
        # --- Build base, add manual *input* flags BEFORE -i ---
        cmd = ["ffmpeg", "-hide_banner", "-y"]

        if manual_input:
            cmd += shlex.split(manual_input)

        if not internal:
            if not multi and start_offset_input:
                cmd += ["-ss", start_offset_input]

            cmd += ["-i", str(input_path)]
        
        
        
        
        
        
        if live_nut:
            if not internal or multi or analyze_audio or analyze_video:
                raise ValueError("NUT playback requires a single-output Internal Factory without analysis.")
            if not manual_input:
                raise ValueError("Internal Factory has no input options.")
            # Let the live destination pace the pipeline.
            cmd[3:3] = ["-nostdin"]
            for value, flag in ((disablevideo, "-vn"), (disableaudio, "-an")):
                if self._truthy(value):
                    cmd.append(flag)
            for flag, value in (
                ("-r", video_framerate), ("-aspect", video_aspect),
                ("-colorspace", adv_colorspace), ("-color_range", adv_colorrange),
                ("-color_trc", adv_colortrc), ("-chroma_sample_location", adv_samplelocation),
                ("-color_primaries", adv_colorprimarties), ("-field_order", adv_fieldorder),
                ("-ar", sample_rate), ("-ac", audio_channels),
                ("-t", encode_length), ("-ss", start_offset),
            ):
                if value:
                    cmd += [flag, value]
            if self._truthy(video_framerate_cfr):
                cmd += ["-fps_mode:v", "cfr"]
            if vf and not vf.endswith("="):
                cmd += ["-vf", vf]
            if size and not self._has_scale(vf):
                cmd += ["-s", size]
            if af and not af.endswith("="):
                cmd += ["-af", af]
            if manual_output:
                cmd += shlex.split(manual_output)
            # Delivery settings are owned by the live destination.
            cmd += ["-sn", "-dn", "-c:v", "rawvideo", "-pix_fmt", live_pixel_format,
                    "-c:a", "pcm_s16le", "-f", "nut", "pipe:1"]
            return cmd

        # ============================
        #      A/V Analysis Reports
        # ============================
        #
        # If Show Report is enabled, run an analysis-only FFmpeg command
        # and return immediately. This avoids creating a converted output file.
        #
        # Report mode may temporarily modify filter strings for command generation,
        # but it must never write those changes back to factory_data or the UI.

        # Audio Reports
        if analyze_audio and show_audio_report:
            if audio_analysis == "loudnorm":
                analysis_filter = af or "loudnorm=I=-24:LRA=7:TP=-2"

                if not analysis_filter.startswith("loudnorm"):
                    raise ValueError(
                        "Audio loudnorm analysis requires AUDIOFILTERS to contain a loudnorm filter."
                    )

                if "," in analysis_filter:
                    raise ValueError(
                        "Loudnorm report mode currently supports only one audio filter."
                    )

                if "print_format=" not in analysis_filter:
                    analysis_filter += ":print_format=json"

                cmd += [
                    "-vn",
                    "-af", analysis_filter,
                    "-f", "null",
                    "-"
                ]
                return cmd

            elif audio_analysis == "volumedetect":
                cmd += [
                    "-vn",
                    "-af", "volumedetect",
                    "-f", "null",
                    "-"
                ]
                return cmd

        # Video Reports
        if analyze_video and show_video_report:
            if video_analysis == "blackdetect":
                analysis_filter = vf or "blackdetect=d=2:pix_th=0.10"

                cmd += [
                    "-an",
                    "-vf", analysis_filter,
                    "-f", "null",
                    "-"
                ]
                return cmd

            elif video_analysis == "blackframe":
                analysis_filter = vf or "blackframe"

                cmd += [
                    "-an",
                    "-vf", analysis_filter,
                    "-f", "null",
                    "-"
                ]
                return cmd

            elif video_analysis == "freezedetect":
                analysis_filter = vf or "freezedetect=n=-60dB:d=2"

                cmd += [
                    "-an",
                    "-vf", analysis_filter,
                    "-f", "null",
                    "-"
                ]
                return cmd

            elif video_analysis == "idet":
                analysis_filter = vf or "idet"

                cmd += [
                    "-an",
                    "-vf", analysis_filter,
                    "-f", "null",
                    "-"
                ]
                return cmd

            elif video_analysis == "signalstats":
                analysis_filter = vf or "signalstats"

                cmd += [
                    "-an",
                    "-vf", analysis_filter,
                    "-f", "null",
                    "-"
                ]
                return cmd
        # End A/V Analysis Reports


        #=======Disable Select Streams
        disablevideo_flag    = str(disablevideo).strip().lower() in ("1", "true", "yes") # Ignore unless True, yes or 1. 
        if disablevideo_flag:
            cmd += ["-vn"]

        disableaudio_flag    = str(disableaudio).strip().lower() in ("1", "true", "yes")
        if disableaudio_flag:
            cmd += ["-an"]
        
        disablesubs_flag    = str(disablesubs).strip().lower() in ("1", "true", "yes")
        if disablesubs_flag:
            cmd += ["-sn"]

        disabledata_flag    = str(disabledata).strip().lower() in ("1", "true", "yes")            
        if disabledata_flag:
            cmd += ["-dn"]

        #=======Video encoding
        if video_codec:
            cmd += ["-c:v", video_codec]
            
        if video_framerate:
            cmd += ["-r", video_framerate]
            
        video_framerate_cfr_flag    = str(video_framerate_cfr).strip().lower() in ("1", "true", "yes")
        if video_framerate_cfr_flag:
            cmd += ["-fps_mode:v", "cfr"]
            
        if video_aspect:
            cmd += ["-aspect", video_aspect]

        if video_flags:
            cmd += ["-flags", video_flags]

        if video_flags2:
            cmd += ["-flags2", video_flags2]

        if video_fflags:
            cmd += ["-fflags", video_fflags]

        if video_movflags:
            cmd += ["-movflags", video_movflags]

        if video_mpvflags:
            cmd += ["-mpv_flags", video_mpvflags]

        if video_bitrate:
            cmd += ["-b:v", video_bitrate]

        if video_crf:
            cmd += ["-crf", video_crf]

        # MATCHMINMAXBITRATE support
        match_minmax = factory_data.get("MATCHMINMAXBITRATE", "False").strip().lower() == "true"
        if match_minmax:
            # Clean up any existing -minrate/-maxrate from manual options (just in case)
            def strip_flag(flagname):
                try:
                    while flagname in cmd:
                        i = cmd.index(flagname)
                        del cmd[i:i+2]
                except:
                    pass
            strip_flag("-minrate")
            strip_flag("-maxrate")
            cmd += ["-minrate", video_bitrate, "-maxrate", video_bitrate]

        # Insert Advanced Video Options Here:
        # Chroma settings
        if adv_colorspace:
            cmd += ["-colorspace", adv_colorspace]
        if adv_colorrange:
            cmd += ["-color_range", adv_colorrange]
        if adv_colortrc:
            cmd += ["-color_trc", adv_colortrc]
        if adv_samplelocation:
            cmd += ["-chroma_sample_location", adv_samplelocation]
        if adv_colorprimarties:
            cmd += ["-color_primaries", adv_colorprimarties]
        # Standards and Fields
        adv_altscan_flag    = str(adv_altscan).strip().lower() in ("1", "true", "yes")
        if adv_altscan_flag:
            cmd += ["-alternate_scan", "1"]
        adv_nonlinearquant_flag    = str(adv_nonlinearquant).strip().lower() in ("1", "true", "yes")
        if adv_nonlinearquant_flag:
            cmd += ["-non_linear_quant", "1"]

        if adv_signalstd:
            cmd += ["-signal_standard", adv_signalstd]
        if adv_seqdispext:
            cmd += ["-seq_disp_ext", adv_seqdispext]
        if adv_fieldorder:
            cmd += ["-field_order", adv_fieldorder]

        adv_intravlc_flag    = str(adv_intravlc).strip().lower() in ("1", "true", "yes")
        if adv_intravlc_flag:
            cmd += ["-intra_vlc", "1"]

        if adv_rcinitoccup:
            cmd += ["-rc_init_occupancy", adv_rcinitoccup]
            
        if adv_bufsize:
            cmd += ["-bufsize", adv_bufsize]
            
        if adv_idc:
            cmd += ["-intra_dc_precision", str(adv_idc)]

        if adv_qmin:
            cmd += ["-qmin", str(adv_qmin)]

        if adv_qmax:
            cmd += ["-qmax", str(adv_qmax)]
            
        # Optional guardrail: qmin should not exceed qmax
        try:
            if adv_qmin and adv_qmax and int(adv_qmin) > int(adv_qmax):
                # clamp or raise warning — here we clamp
                cmd[-1] = adv_qmin  # replace qmax value
        except ValueError:
            pass
        
        # Timecode Support 
        if tc_mode == "DF":
            if not tc_start:
                tc_start = "00:00:00;00"
            cmd += ["-timecode", tc_start]

        elif tc_mode == "NDF":
            if not tc_start:
                tc_start = "00:00:00:00"
            cmd += ["-timecode", tc_start]
           
        tc_gop_flag    = str(tc_gop).strip().lower() in ("1", "true", "yes")
        
        if tc_gop_flag:
            if not tc_start:
                tc_start = "00:00:00;00"
            cmd += ["-gop_timecode", tc_start]
        
        # Default:
        # Do nothing. Let FFmpeg use its own behavior.
        
        
        
        # End Advanced Video:

        if video_profile:
            cmd += ["-profile:v", video_profile]
        if video_profile_level:
            cmd += ["-level:v", video_profile_level]
        
        
        if video_preset:
            cmd += ["-preset", video_preset]
        if gop_size:
            cmd += ["-g", gop_size]
        if bframes:
            cmd += ["-bf", bframes]
        if frame_strategy:
            cmd += ["-b_strategy", frame_strategy]
        if video_format:
            cmd += ["-video_format", video_format]
        if video_tags:
            cmd += ["-tag:v", video_tags]
   
            
        # --- VIDEO filters / size
        if vf and not vf.endswith("="):
            cmd += ["-vf", vf]    
        # Only add -s if user didn't already scale in -vf
        if size and not self._has_scale(vf):
            cmd += ["-s", size]          
        if pix_format:
            cmd += ["-pix_fmt", pix_format]

            
        #=======Subtitles
        # normalize the flag (handles None, "false", "False", etc.)
        removea53cc_flag    = str(removea53cc).strip().lower() in ("1", "true", "yes")
        
        if subtitle:
            cmd += ["-c:s", subtitle]
        if removea53cc_flag and video_codec not in ("copy", "", None):
            cmd += ["-a53cc", "0"]

        #=======Audio encoding
        if audio_codec:
            cmd += ["-c:a", audio_codec]
        if audio_bitrate:
            cmd += ["-b:a", audio_bitrate]
        if sample_rate:
            cmd += ["-ar", sample_rate]
        if audio_channels:
            cmd += ["-ac", audio_channels]
        if audio_tags:
            cmd += ["-tag:a", audio_tags]

        # Audio Filters
        
        # ============================
        #    Automatic Loudnorm Pass
        # ============================
        if (
            analyze_audio
            and not show_audio_report
            and audio_analysis == "loudnorm"
            and af
            and af.startswith("loudnorm")
        ):
            if not preview:
                if internal:
                    raise NotImplementedError("Automatic two-pass loudnorm is not supported for internal factories")
                measured = self._run_loudnorm_analysis(input_path, af)
                target_i = float(self._parse_loudnorm_targets(af)["I"])
                input_i = float(measured["input_i"])

                print(
                    f"[LOUDNORM ANALYSIS] "
                    f"File: {Path(input_path).name} | "
                    f"Input: {measured['input_i']} LUFS | "
                    f"Target: {target_i} LUFS"
                )

                delta = abs(input_i - target_i)
                tolerance = 0.3

                if delta <= tolerance:
                    print(
                        f"INFO: Loudness already within tolerance "
                        f"({input_i} LUFS target {target_i} LUFS). "
                        f"Rendering without loudnorm."
                    )

                    af = ""
                else:
                    af = self._build_loudnorm_second_pass_filter(af, measured)

                    print(
                        f"[LOUDNORM RENDER] "
                        f"Applying correction: "
                        f"{input_i} LUFS -> {target_i} LUFS "
                        f"(delta {delta:.2f} LU)"
                    )
                
        #    END Automatic Loudnorm Pass
        
        if af and not af.endswith("="):
            cmd += ["-af", af]
        
        #=======Stream mapping
        if video_stream_id:
            cmd += ["-streamid:v", video_stream_id]
        if audio_stream_id:
            cmd += ["-streamid:a", audio_stream_id]
        if subs_stream_id:
            cmd += ["-streamid:s", subs_stream_id]



        #=======Output seeking (single output only)
        if not multi:
            if encode_length:
                cmd += ["-t", encode_length]
            if start_offset:
                cmd += ["-ss", start_offset]

        #======= MULTI-OUTPUT + Manual options
        if manual_output:
            cmd += shlex.split(manual_output)

        if not multi:
            # Automatically write the current creation timestamp to containers
            # that support it. FFmpeg does not generate this metadata by default.
            creation_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            cmd += ["-metadata", f"creation_time={creation_time}"]

            if force_format:
                cmd += ["-f", force_format]

            cmd.append(output_path.as_posix())

        else:
            # Safety rail: require explicit destinations in MANUALOPTIONSOUTPUT
            if not (manual_output and manual_output.strip()):
                raise ValueError(
                    "MULTIOUTPUT=True but MANUALOPTIONSOUTPUT is empty; "
                    "no outputs would be produced."
                )

        #print("DEBUG final cmd:", cmd)
        return cmd

#======

    @staticmethod
    def _has_scale(vf: str) -> bool:
        """Return True if the -vf chain already contains a scaler."""
        if not vf:
            return False
        s = "".join(vf.split()).lower()  # strip whitespace
        # cover common scaler variants so we don't double-scale
        return any(tag in s for tag in (
            "scale=",        # classic software scaler
            "zscale=",       # zimg
            "scale_cuda=",   # CUDA
            "scale_npp=",    # NVENC/NPP
            "scale_vaapi=",  # VAAPI
            "scale_qsv=",    # QuickSync
            "scale2ref=",
        ))

    @staticmethod
    def _looks_wh(size: str) -> bool:
        """Return True if size looks like WIDTHxHEIGHT (e.g., 1920x1080)."""
        if not size:
            return False
        size = size.strip().lower()
        # very light validation; adjust if you allow things like 1920x1080:flags=...
        import re
        return re.fullmatch(r"\d{2,5}x\d{2,5}", size) is not None

#===Build streaming flags
    def build_streaming_flags(self, factory_data):
        flags = []

        video_codec     = factory_data.get("VIDEOCODECS", "").strip()
        video_flags     = factory_data.get("FLAGS", "").strip()
        video_flags2    = factory_data.get("FLAGS2", "").strip()
        video_fflags    = factory_data.get("FFLAGS", "").strip()
        video_movflags  = factory_data.get("MOVFLAGS", "").strip()
        audio_codec     = factory_data.get("AUDIOCODECS", "").strip()
        audio_bitrate   = factory_data.get("AUDIOBITRATE", "").strip()
        audio_channels  = factory_data.get("AUDIOCHANNELS", "").strip()
        preset          = factory_data.get("VIDEOPRESET", "").strip()
        video_bitrate   = factory_data.get("VIDEOBITRATE", "").strip()
        vf_string       = (factory_data.get("VIDEOFILTERS","") or "").strip()
        size            = (factory_data.get("VIDEOSIZE","") or "").strip()
        af_string       = (factory_data.get("AUDIOFILTERS","") or "").strip()
        
        pix_format      = factory_data.get("VIDEOPIXFORMAT", "").strip()

        if video_codec:
            flags += ["-c:v", video_codec]
        if video_flags:
            flags += ["-flags", video_flags]
        if video_flags2:
            flags += ["-flags2", video_flags2]
        if video_fflags:
            flags += ["-fflags", video_fflags]
        if video_movflags:
            flags += ["-movflags", video_movflags]
        if video_bitrate:
            flags += ["-b:v", video_bitrate]
        if preset:
            flags += ["-preset", preset]
        if audio_codec:
            flags += ["-c:a", audio_codec]
        if audio_bitrate:
            flags += ["-b:a", audio_bitrate]
        if audio_channels:
            flags += ["-ac", audio_channels]        
        if vf_string and not vf_string.endswith("="):
            flags += ["-vf", vf_string]
        if size and not self._has_scale(vf_string):
            flags += ["-s", size]
        if af_string and not af_string.endswith("="):
            flags += ["-af", af_string]
        if pix_format:
            flags += ["-pix_fmt", pix_format]

        # Optional: add more streaming-friendly flags like -tune zerolatency
        return flags
    

# ============================
#      Build Streaming Command
# ============================
    def _build_live_input_args(
        self, *, manual_input: str, video_input: str, audio_input: str,
        video_input_format: str, audio_input_format: str,
        re_for_file_inputs: bool,
    ) -> list[str]:
        """Shared input arguments for streaming and recording.

        Preserve the existing ordering and manual-input override semantics.
        """
        import shlex

        args: list[str] = []
        tokens = shlex.split(manual_input) if manual_input else []
        if "-i" in tokens:
            return tokens

        def add_input(fmt: str, src: str, *, pre_first: bool = False):
            if not src:
                return
            fmt_norm = (fmt or "").strip().lower()
            is_filelike = fmt_norm in ("file", "", "concat")
            if pre_first and not is_filelike:
                args.extend(tokens)
            if not is_filelike and fmt_norm:
                args.extend(["-f", fmt_norm])
            if is_filelike and re_for_file_inputs:
                args.append("-re")
            args.extend(["-i", src])

        video_is_capture = bool(video_input) and (
            (video_input_format or "").strip().lower() not in ("file", "", "concat")
        )
        add_input(video_input_format, video_input, pre_first=video_is_capture)
        add_input(audio_input_format, audio_input)
        return args


    def build_streaming_command(
        self,
        factory_data: dict,
        *,
        video_input: str = "",
        audio_input: str = "",
        video_input_format: str = "",
        audio_input_format: str = "",
        output_url: str = "",
        re_for_file_inputs=False,
    ) -> list[str]:
        """
        Build the ffmpeg command for streaming.

        Ordering:
        - If MANUALOPTIONSINPUT contains any -i, treat it as verbatim input graph and paste as-is.
        - Else: treat MANUALOPTIONSINPUT (if present) as *pre-video* options, then inject UI inputs:
                [pre-video opts]  -i <video>   [ -f <audio_fmt> ] -i <audio>
        - Append widget-driven flags via build_streaming_flags(factory_data).
        - Append MANUALOPTIONS (post-input overrides).
        - Append -f FORCEFORMAT (if any), then the output_url.
        """
        import shlex

        if not output_url:
            raise ValueError("Missing output_url for streaming command.")

        factory_data = substitute_factory_variables(
            factory_data,
            factory_name=factory_data.get("STREAMINGFACTORYNAME")
        )

        # -------------------- config / toggles --------------------
        manual_input    = (factory_data.get("MANUALOPTIONSINPUT", "") or "").strip()
        manual_output   = (factory_data.get("MANUALOPTIONSOUTPUT", "") or "").strip()
        force_format    = (factory_data.get("FORCEFORMAT", "") or "").strip()

        # New widgets / fields
        include_tqs     = (factory_data.get("INCLUDETQS", "True") or "True").strip().lower() == "true"
        tqs_size        = (factory_data.get("TQSSIZE", "512")    or "512").strip() or "512"
        low_latency     = (factory_data.get("LOWLATENCYINPUT", "False") or "False").strip().lower() == "true"
        auto_map_av     = (factory_data.get("AUTOMAPAV", "False")        or "False").strip().lower() == "true"
        factory_name    = (factory_data.get("STREAMINGFACTORYNAME", "")  or "").strip()

        cmd = ["ffmpeg", "-hide_banner", "-y"]

        # Low-latency global hint (safe on live inputs; harmless on files)
        if low_latency:
            # keep this minimalist; avoids big buffering without breaking demuxers
            cmd += ["-fflags", "nobuffer"]

        # -------------------- INPUTS --------------------
        cmd.extend(self._build_live_input_args(
            manual_input=manual_input,
            video_input=video_input,
            audio_input=audio_input,
            video_input_format=video_input_format,
            audio_input_format=audio_input_format,
            re_for_file_inputs=re_for_file_inputs,
        ))

        # Output thread queue
        if include_tqs and tqs_size:
            cmd += ["-thread_queue_size", str(tqs_size)]

        # -------------------- FLAGS FROM WIDGETS --------------------
        cmd += self.build_streaming_flags(factory_data)

        # -------------------- AUTO MAP (optional) --------------------
        if auto_map_av and not any(tok == "-map" for tok in cmd):
            # Count inputs by number of -i tokens added
            num_inputs = sum(1 for t in cmd if t == "-i")
            if num_inputs >= 2:
                cmd += ["-map", "0:v:0", "-map", "1:a:0"]
            elif num_inputs == 1:
                # Map video from the single input to be explicit (helps some muxers)
                cmd += ["-map", "0:v:0"]

        # -------------------- MANUAL (post-input overrides) --------------------
        if manual_output:
            cmd += shlex.split(manual_output)

        # Optional: tag the factory name as metadata if provided (harmless for FLV/TS)
        if factory_name:
            cmd += ["-metadata", f"comment=Streamed by {factory_name}"]

        # -------------------- MUXER + DESTINATION --------------------
        if force_format:
            cmd += ["-f", force_format]
        cmd.append(output_url)

        return cmd



    # ============================
    #      Build Recording Command
    # ============================    
    def build_recording_command(
        self,
        factory_data: dict,
        *,
        video_input: str = "",          # e.g. ":0.0+0,0" (desktop) or "/path/to/file" or "rtmp://..."
        audio_input: str = "",          # e.g. "default" (Pulse), or "" for none
        video_input_format: str = "",   # "x11grab", "file", "gdigrab" (future Windows), etc.
        audio_input_format: str = "",   # "pulse", "alsa", "dshow" (future Windows), etc.
        output_path: str = "",          # full path resolved by UI (folder + filename template)
        re_for_file_inputs: bool = True,
        factory_name=None,
    ) -> list[str]:
        """
        Build a file-recording ffmpeg command using the same flags as streaming/encode.
        Input graph handling mirrors build_streaming_command(...), but destination is a file.
        """
        import shlex
        if not output_path:
            raise ValueError("Missing output_path for recording.")

        factory_data = substitute_factory_variables(
            factory_data, factory_name=factory_name
        )

        manual_input  = (factory_data.get("MANUALOPTIONSINPUT", "") or "").strip()
        manual_output = (factory_data.get("MANUALOPTIONSOUTPUT", "") or "").strip()
        force_format  = (factory_data.get("FORCEFORMAT", "") or "").strip()

        # toggles also used in streaming:
        include_tqs = (factory_data.get("INCLUDETQS", "True") or "True").strip().lower() == "true"
        tqs_size    = (factory_data.get("TQSSIZE", "512")    or "512").strip() or "512"
        low_latency = (factory_data.get("LOWLATENCYINPUT", "False") or "False").strip().lower() == "true"

        cmd = ["ffmpeg", "-hide_banner", "-y"]
        if low_latency:
            cmd += ["-fflags", "nobuffer"]

        cmd.extend(self._build_live_input_args(
            manual_input=manual_input,
            video_input=video_input,
            audio_input=audio_input,
            video_input_format=video_input_format,
            audio_input_format=audio_input_format,
            re_for_file_inputs=re_for_file_inputs,
        ))

        # Output thread queue
        if include_tqs and tqs_size:
            cmd += ["-thread_queue_size", str(tqs_size)]

        # Reuse your existing flag builder (same knobs as streaming/encodes)
        cmd += self.build_streaming_flags(factory_data)

        # Post-input manual overrides
        if manual_output:
            cmd += shlex.split(manual_output)

        # Muxer/format and destination
        if force_format:
            cmd += ["-f", force_format]
        cmd.append(str(output_path))
        return cmd


