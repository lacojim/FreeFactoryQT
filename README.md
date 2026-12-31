# FreeFactoryQt

**Serving broadcast television since 2013.**

<!-- SCREENSHOT: FreeFactory project/history image — replace/update the existing image below -->
<img width="836" height="470" alt="FreeFactory project image" src="https://github.com/user-attachments/assets/3c8a09d2-1df2-4b8a-913a-a5e8a70b4c62" />

FreeFactoryQt is an open-source media processing and automation system for Linux, powered by FFmpeg. It combines unattended watch-folder processing with a desktop Factory Builder, command-line conversion, streaming and recording.

**Configure a workflow once. Let FreeFactory do the rest.**

<!-- SCREENSHOT: FreeFactory banner — replace/update the existing artwork below -->
![FreeFactory project artwork](https://github.com/user-attachments/assets/9cca7be8-736b-4768-8cd6-79cbd008605a)

[Installation](#installation) · [Documentation](Docs/) · [Changelog](CHANGELOG.md) · [Fedora packages](https://copr.fedorainfracloud.org/coprs/lexridge/freefactoryqt/)

## Automated media processing with watch folders

The FreeFactory **Notify Service** monitors local or network-accessible drop folders. Each folder is assigned its own Factory, with its own processing settings and output destination.

```text
Local or shared drop folder → Notify Service → Assigned Factory → Output folder
```

Copy media into a monitored folder. The background service runs the assigned workflow and delivers the completed output to the configured destination. The desktop application does not need to be running.

For example, a TV station can have separate drop folders for its broadcast video format, audio conversion and other delivery requirements. Operators need only copy files into the right folder — no FFmpeg commands or local conversion software required. This approach also works for production houses, educational and government facilities, content creators and individual users. A dedicated FreeFactory server is recommended for high-volume processing.

<!-- SCREENSHOT: Watch folders and configured Factories — insert screenshot here -->

## What is a Factory?

A Factory is a reusable set of media processing settings: formats, codecs, filters, timing, output and other FFmpeg options. Factories can be imported, exported and shared. On another installation, verify the required FFmpeg capabilities and adjust the output and notify directories as needed.

| Workflow | How it works |
| --- | --- |
| **Automated** | Unattended local or network-accessible watch folders |
| **Desktop** | Drag-and-drop conversion and batch queues with mixed Factories |
| **Command line** | Shell scripts, cron and desktop file-manager actions |

Factory Types include audio-only, audio/video, internal, streaming and recording. Execution methods vary by Factory Type.

## Interactive conversion and the Factory Builder

Build and edit Factories from the Qt desktop interface, without giving up direct access to advanced FFmpeg options.

- Database-driven pixel formats, encoder presets, profiles and muxer/codec compatibility information.
- Reusable drag-and-drop Flag Builders with ordering, descriptions and previews for `-flags`, `-flags2`, `-fflags`, `-movflags` and MPV flags (`mpvflags`).
- Audio analysis in report-only or analysis-and-render modes, including two-pass workflows. Video analysis currently produces reports only.
- Dedicated Final Output and Dropbox, Manual Options, Timing Controls and Factory Management tabs, with direct navigation from GOP/Frame Control to Timing Controls.
- Searchable help drawn from the selected FFmpeg executable.

<!-- SCREENSHOT: Factory Builder — replace/update the existing image below -->
<img width="1114" height="788" alt="FreeFactoryQt desktop interface" src="https://github.com/user-attachments/assets/2f74bfc0-a3a7-475a-9e73-bfbc1d18ad81" />

<details>
<summary>More desktop screenshots</summary>

<!-- SCREENSHOT: Drag-and-drop conversion and batch queue — replace/update the existing image below -->
<img width="1110" height="779" alt="Drag-and-drop and batch conversion" src="https://github.com/user-attachments/assets/660c050e-b06b-4ce2-910a-7a9848ad9fa4" />

<!-- SCREENSHOT: Factory presets and codec configuration — replace/update the existing image below -->
<img width="1100" height="748" alt="FFmpeg presets and Factory Builder" src="https://github.com/user-attachments/assets/b28ab8c8-06b0-4b5e-994d-d1f284b6cb8b" />

<!-- SCREENSHOT: Editable Factory advanced settings — replace/update the existing image below -->
<img width="1110" height="777" alt="Advanced Factory options" src="https://github.com/user-attachments/assets/43a0d33a-c946-442f-8321-831088416e29" />

<!-- SCREENSHOT: Output, timing and management tabs — replace/update the existing image below -->
<img width="852" height="277" alt="Factory Builder output tabs" src="https://github.com/user-attachments/assets/e1a0fe02-e7c1-42da-99df-2f08ba546cb0" />

</details>

## Command-line automation

Run a saved file-processing Factory without opening the desktop interface:

```bash
freefactory run Audio2MP3 MyFavoriteSong.flac -o /MyMp3Collection
```

The optional `-o` overrides the saved output directory. Integrate Factories into shell scripts, cron jobs or right-click desktop file-manager actions.

| Command | Purpose |
| --- | --- |
| `run` | Run an existing Factory on a media file |
| `list` | List available Factory files |
| `check` | Check Factory file formatting |
| `duplicates` | Detect shared `NOTIFYDIRECTORY` assignments |
| `backup` | Back up Factory files to ZIP |
| `export` | Export sanitized Factory copies |
| `import` | Import Factory files or ZIP archives |

Common `run` options: `-y` (overwrite), `-n` (no overwrite), `--ask` (prompt before overwriting), `-o DIR` (output directory), `--dry-run` (display FFmpeg command without executing). Export options include `-d DIR` and `--zip`.

Use `freefactory -h` or `freefactory COMMAND -h` for detailed usage. CLI operations share the `factory_operations.py` library. Streaming and recording are not currently advertised as CLI workflows.

<!-- SCREENSHOT: FreeFactory CLI terminal usage — insert screenshot here -->

## Streaming, recording and Internal Factories

Manage streaming and recording workflows from the desktop.

<!-- SCREENSHOT: Stream and Record Manager — insert screenshot here -->

Internal Factories use FFmpeg's internal sources and filters to generate test patterns, countdowns, procedural video and synthesized audio. Examples include a Mandelbrot animation and a frame cadence test.

Internal Factories can render to disk or deliver live audio and video to FFplay or Blackmagic DeckLink. Live output uses an uncompressed NUT pipeline supporting multiple inputs and filters without intermediate files. FFplay offers live monitoring modes, while DeckLink supports device discovery and progressive output format validation, including fractional frame rates. DeckLink requires a compatible FFmpeg build (see [Docs](Docs/)).

Stop live output from the UI. FreeFactory warns when an Internal Factory writes to disk without a Duration.

<!-- SCREENSHOT: Internal Factory live output / FFplay monitoring — insert screenshot here -->

## Installation

FreeFactory is included with [AV Linux](https://www.bandshed.net/2026/03/01/av-linux-and-mx-moksha-25-1-released/) and available through the [FreeFactoryQt Fedora COPR repository](https://copr.fedorainfracloud.org/coprs/lexridge/freefactoryqt/). Fedora 42, 43 and 44 are documented package targets; check COPR for package availability.

We welcome package maintainers for more Linux distributions.

### Manual installation (Recommended)

Requirements: Python 3, PyQt6 and FFmpeg. Watch-folder automation additionally requires `inotifywait`.

1. Create the installation directory:

   ```bash
   sudo mkdir -p /opt/FreeFactory
   ```

2. Extract the release ZIP contents into `/opt/FreeFactory/`.
3. Launch FreeFactoryQt:

   ```bash
   cd /opt/FreeFactory/bin
   python3 main.py
   ```

4. Optionally create a desktop launcher.

For Git installations, the included `setup.sh` configures shared database directories and permissions. FreeFactory has been tested with FFmpeg 7 and newer; available features depend on the installed FFmpeg build.

### Set up the Notify Service

To enable watch-folder automation, install the background service using the included setup script:

```bash
./setup-notifyservice.sh
```

The menu offers install/enable or uninstall in USER and SYSTEM-WIDE modes. System-wide installation requires sudo.

For a USER-mode installation, activate the service:

```bash
systemctl --user start freefactory-notify
systemctl --user enable freefactory-notify
```

The service can also be started and stopped from within FreeFactoryQt. For each watched-folder workflow, configure the Factory's Notify directory (input) and Output directory (destination).

The desktop interface and background Python service (`FreeFactoryConversion.py`) run independently and share `core.py`. Install the service for watch-folder workflows; it is not required for desktop or CLI conversion.

<!-- SCREENSHOT: Global and background service controls — replace/update the existing image below -->
<img width="1102" height="750" alt="Global and Notify Service controls" src="https://github.com/user-attachments/assets/7fcf886b-e854-48c4-8b35-cf77f4621d24" />

## Factory management and advanced tools

**FactoryTools** imports, exports and backs up Factory files, checks integrity and shared notify folders, and supports adding or removing Factory keys. Launch standalone or through the menu or **Ctrl+T**.

<!-- SCREENSHOT: FactoryTools utility — replace/update the existing image below -->
<img width="678" height="406" alt="FactoryTools management utility" src="https://github.com/user-attachments/assets/0637cd44-bd45-46a3-b1ed-d7966137ea88" />

**FFmpeg options database:** The SQLite database is generated for the installed FFmpeg build, with encoder presets and profiles, global named options, supplemental definitions and muxer/codec compatibility information from the shared-library API. The Global tab provides database status, rebuild and log-viewer controls. The ten-stage, 21-table rebuild includes live progress, startup validation, backups, logging, integrity checks, protection against concurrent rebuilds and atomic replacement. Missing or invalid databases require rebuilding; a different FFmpeg build may prompt a rebuild. Use the included `rebuilddb.sh` for command-line rebuilding.

**FFmpeg Help** provides version-specific documentation from the selected FFmpeg executable.

<!-- SCREENSHOT: Advanced FFmpeg Help — replace/update the existing image below -->
<img width="1261" height="752" alt="FFmpeg Help tab" src="https://github.com/user-attachments/assets/dc514017-a24a-4854-b779-09a91c728c27" />

### Manual input and output options

Store independent input/output option fragments in the Manual Options tab. The examples below are stored Factory fields, not complete shell commands.

<details>
<summary>Manual FFmpeg option examples</summary>

**Manual Input Ops** — X11 and PulseAudio capture example:

```text
-thread_queue_size 512 -f x11grab -framerate 60 -video_size 1920x1080 -i :0.0+1920,2160 -thread_queue_size 512 -f pulse -i default
```

**Manual Output Ops** — specialized MPEG encoding example:

```text
-intra_vlc 1 -bufsize 17825792 -rc_init_occupancy 17825792 -bf 2 -non_linear_quant 1 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -seq_disp_ext 1 -video_format component -color_range 1 -chroma_sample_location topleft -signal_standard 4 -dc 8 -qmin 5 -qmax 23 -g 12 -field_order tt -top 1 -flags +ildct+ilme -alternate_scan 1
```

The appropriate options depend on the source, hardware, selected codecs, output format and FFmpeg build. FreeFactory assists with compatible choices but cannot validate every possible option combination.

</details>

## History and development

FreeFactory began as a collection of shell scripts developed by James Hines (Lexridge), a broadcast engineer with over 40 years of experience. In use at a television station since 2013, it evolved through a Tcl/Tk interface into the Python 3 and Qt 6 application developed by James Hines and Karl Swisher. The current Python conversion service replaced the legacy Tcl version on August 22, 2025.



See the [changelog](CHANGELOG.md) for release history and [Docs](Docs/) for technical documentation.

FreeFactory is open-source software; see the repository license for terms.

Questions, ideas and contributions are welcome. Contact: lacojim at gmail dot com.
