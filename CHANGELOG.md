# Changelog
All notable changes to this project will be documented in this file.

This project loosely follows [Keep a Changelog](https://keepachangelog.com/) and [Semantic Versioning](https://semver.org/).

## [1.1.91-dev] - 2026-12-20

### Added
- Added database-driven Audio and Video Filter Builders using a shared, reusable filter editor.
- Added drag-and-drop filter selection, removal, and ordering, with support for multiple instances of the same filter and independent parameters.
- Added detailed, on-demand filter documentation retrieved from the configured FFmpeg executable.
- Added real-time generated filter chain previews.
- Added Audio and Video Filter Preset selectors for quickly appending predefined filters or complete filter chains.

### Changed
- Reorganized the Audio and Video tabs to accommodate the new Filter Builders, editable collectors, clear buttons, and preset selectors.
- Repurposed the original filter combo boxes as quick-insert preset selectors that automatically reset after each selection.
- Integrated filter collectors and preset controls with codec copy-lock behavior and Factory Summary navigation.
- Removed obsolete filter combo-box compatibility and synchronization code.
- Retained existing AUDIOFILTERS and VIDEOFILTERS Factory parameters without requiring Factory migration or database rebuilding.

### Tested
- Verified preservation of quoted expressions, escaped characters, filter order, and repeated filters.
- Successfully tested existing Factory loading, saving, command generation, and rendering, including the Create_Countdown Internal Factory.

## [1.1.90-dev] - 2026-12-19

### Added
- Added real-time Internal Factory output to FFplay and Blackmagic DeckLink, alongside existing file rendering.
- Added live audio and video delivery through an uncompressed NUT pipeline, supporting multiple inputs, filters, and FFplay monitoring modes without intermediate files.
- Added DeckLink device discovery and output format validation, including fractional frame rates. Progressive modes are currently supported; requires a DeckLink-enabled FFmpeg build. There are instructions how to do this in the Docs folder.
- Added a Stop button for live Internal Factory playback.
- Added a warning for Internal Factories writing to disk if there is no Duration set.
- Added Mandelbrot fractal animation and frame cadence test Factory examples.
- Added `setup.sh` to configure shared database directories and permissions for Git installations.
- Added a DeckLink Hardware Information button to the FFmpeg Help tab, displaying detected output devices, device IDs, supported video resolutions, frame rates, and output mode identifiers using the configured FFmpeg executable.

### Changed
- Automatic discovery of the installed FFmpeg executable for new configurations.
- Verified database generation with FFmpeg 7.1.5, 8.1.1, and 9.1.
- Expanded both Start Offset fields to accommodate millisecond precision.
- Updated documentation for Factory Variables and FFmpeg Database Management.


## [1.1.80-dev] - 2026-12-13

### Added
- Integrated the SQLite FFmpeg options database into FreeFactoryQt. Only a year late. :D
- Added a ten-stage database rebuild system generating 21 tables based on the installed FFmpeg build.
- Added `rebuilddb.sh` for command-line database rebuilding.
- Added FFmpeg Database Management to the Global tab with status, rebuild, and log viewer controls.
- Added automatic startup validation, mandatory rebuilding of missing or invalid databases, and rebuild recommendations when the FFmpeg build changes.
- Added a modal rebuild dialog with live progress output.
- Added automatic backups, logging, integrity validation, concurrent rebuild protection, and atomic database replacement.
- Added database-driven encoder preset and profile discovery with supplemental definitions and validation.
- Added muxer-to-codec compatibility discovery using the FFmpeg shared-library API.
- Added global FFmpeg options and associated named values to the database.
- Added a Flag Builders tab with five reusable drag-and-drop flag editors supporting ordering, descriptions, and generated flag previews.
- Added hyperlink navigation from GOP/Frame Control to Timing Controls.

### Changed
- Completely redesigned the FFmpeg database schema and builder scripts.
- Replaced hardcoded encoder presets and profiles with SQLite queries.
- Replaced legacy flag checkboxes and management code with database-driven editors while retaining editable collectors and Factory compatibility.
- Replaced brute-force encoder compatibility probing with shared-library queries.
- Relocated the database, backups, and logs to `/var/lib/freefactory/`, with shared access through the `freefactory` system group.
- Increased GUI font sizes to improve readability.
- Updated the FFmpeg database README.


## [1.1.79-dev] - 2026-12-07

### Added
- Added independent input-side Start Offset control to the Timing Controls tab.
- Added `STARTTIMEOFFSETINPUT` Factory parameter, supporting FFmpeg input-side seeking before the input declaration.
- Added support for combined input-side and output-side seeking.

### Changed
- Reorganized the Timing Controls tab to distinguish input-side Start Offset, output-side Start Offset, and Encode Length.
- Standardized timing control placeholders to `hh:mm:ss[.xxx]`.
- Updated Factory Summary to recognize all three timing controls.
- Removed the Custom menu and relocated Add Factory to Stream Table to the Tools menu below Open Factory Tools. Retained the Ctrl+Ins keyboard shortcut.

### Fixed
- Disabled automatic timing controls when Multi-Output is enabled to prevent FFmpeg processing conflicts.


## [1.1.78-dev] - 2026-12-06

### Changed
- Improved GUI menu font readability while preserving selection highlighting.

### Tested / Notes
- Investigated premature playback termination in the Create_Amiga_Plasma Internal Factory. Isolated the issue to the FFmpeg `global_sidx` MOV flag.
- Verified successful playback using `faststart` alone and in combination with `prefer_icc`. No FreeFactory code changes were required.

## [1.1.77-dev] - 2026-12-06

### Fixed
- **Multi-Output Timing Controls:** Disabled Encode Length and Start Offset whenever Multi-Output is enabled.
- Updated the command builder to prevent automatic insertion of `-t` and `-ss` when Multi-Output is enabled, avoiding unintended application of timing controls to only the first output.
- Multi-Output timing must now be specified through Manual Input Options or Manual Output Options.
- Existing saved timing values are preserved and become available again when Multi-Output is disabled.
- Updated the GUI status message to reflect these changes.
- Successfully tested six-channel discrete audio extraction using an input-side duration limit.

## [1.1.76-dev] - 2026-12-06

### Changed
- **Factory Variable Consolidation:** Integrated `{STEM}` and `{OUTDIR}` into the shared `factory_variables.py` module, bringing the total number of supported Factory variables to 15.
- Removed the redundant Multi-Output token expansion helper from `core.py`.
- `{STEM}` resolves to the input filename without its extension, or the Factory name for Internal Factories.
- `{OUTDIR}` resolves to the configured output directory, including a trailing path separator.
- Legacy lowercase `{stem}` and `{outdir}` variables are no longer supported. Existing Factories using these variables must be updated to uppercase.
- Verified command generation and successful Multi-Output rendering.
- Streaming and Recording variable handling remains under review.

## [1.1.75-dev] - 2026-12-06

### Added
- **FFplay Integration:** Added a dedicated drag-and-drop media playback area with five selectable viewing modes:
  - Normal
  - Waveform
  - Vectorscope
  - Histogram
  - Broadcast Mon
- Broadcast Monitor mode combines video playback with multiple video analysis scopes.
- FFplay runs as a detached process, allowing continued use of FreeFactory during playback.
- Users can cycle through configured video filters and native FFplay visualization modes using the `W` key.

## [1.1.74-dev] - 2026-12-06

### Added
- **Factory Variables:** Introduced a centralized Factory variable substitution system through the new `factory_variables.py` module.
- Variable substitution is supported in Manual Input Options, Manual Output Options, Video Filters, and Audio Filters.
- Initial supported variables:
  - `{FACTORYNAME}`
  - `{ENCODELENGTH}`
  - `{DURATION}`
  - `{VIDEOWIDTH}`
  - `{VIDEOHEIGHT}`
  - `{VIDEOSIZE}`
  - `{VIDEOFRAMERATE}`
  - `{TOTALFRAMES}`
  - `{AUDIOCHANNELS}`
  - `{AUDIOSAMPLERATE}`
  - `{OUTPUTDIRECTORY}`
  - `{DATE}`
  - `{TIME}`
- Variables are resolved during command generation without modifying the original Factory data.
- Variables are evaluated only when referenced, with descriptive error messages for missing or invalid values.
- Native FFmpeg expressions and unrecognized variable tokens are preserved.


## [1.1.73-dev] - 2026-11-29
- Fixed FFmpeg 9.1 compatibility with the `-thread_queue_size` (TQS) option by relocating it from the input arguments to the output arguments in both the Streaming and Recording command builders. Existing Factory settings are preserved, and no Factory migration is required.
- Successfully tested both Streaming and Recording under FFmpeg 9.1. Backward compatibility testing with FFmpeg 8.1 and 9.0 is pending.

## [1.1.72-dev] - 2026-11-25
- Restructured **Factory Summary**. This field now only shows which tabs are used in the creation of the factory. This is designed to help users locate options that may be buried deep in the UI, such as in the Flags Builders.
- Added a Clear button to the Stream Log window.

## [1.1.71-dev] - 2026-11-24

### Added
- **Internal Factory Execution:** Implemented support for Factories that generate media without requiring an external input file. Internal Factories can generate procedural video, synthesized audio, test patterns, countdowns, and other media using FFmpeg's internal sources and filters.
- **CLI Support:** Extended `freefactory run` to execute Internal Factories without an input filename. Supports automatic output filename generation, sequential filename numbering, explicit output filenames, overwrite protection, and dry-run command preview.
- **Run Internal Factory:** Activated the previously unused Run Internal Factory button in the Factory Builder. Execution uses the shared `factory_operations.py` backend and runs in a background thread to maintain GUI responsiveness.
- **Internal Factory UI State:** Automatically disables the Batch File Processing tab, Drop Zone, and associated Clear button when an Internal Factory is loaded. Normal widget functionality is restored when switching to a non-Internal Factory.
- **Command Preview:** Added support for generating and displaying inputless FFmpeg commands.
- **New Internal Factory:** `Create_Amiga_Plasma` generates an animated, retro Amiga-inspired plasma effect with a synthesized stereo soundtrack, requiring no external media assets.

### Fixed
- **Conversion Log Paths:** Corrected a longstanding path construction bug in `FreeFactoryConversion.py` that could cause conversion logs to be written outside the configured log directory when processing files located directly beneath the filesystem root.
- **Batch Queue Protection:** Added safeguards against changing Factories during active batch processing, along with confirmation before clearing pending queue entries when switching Factories.

### Tested / Notes
- Verified Internal Factory execution through both the GUI and CLI.
- Verified automatic sequential output filenames and explicit output filename handling.
- Successfully generated SMPTE HD color bars, countdowns, and procedural audiovisual animations.
- Verified Internal Factory widget ghosting, Command Preview, and restoration of normal drag-and-drop conversion functionality.
- Internal Factory execution shares the existing conversion backend rather than introducing a separate processing engine.
- Batch queue protection requires additional regression testing.


## [1.1.70-dev] - 2026-11-22

### Added
- **Filter by Factory Type** Added a Filter by Type checkbox to the Factory Selection panel. When enabled, the Factory List displays only Factories matching the selected Factory Type. Filtering supports user-defined types and includes Factories with undefined types. Particularly useful when managing large Factory collections.

## [1.1.69-dev] - 2026-11-21

### Added
- **FreeFactory CLI:** Introduced the `freefactory` command-line utility, backed by the shared `factory_operations.py` library. Commands include `run`, `list`, `check`, `duplicates`, `backup`, `export`, and `import`.
- **Run Factory:** Execute a named factory against an input file using the factory directory configured in `.freefactoryrc`. Supports dry-run command preview, an optional output-directory override, automatic output filename numbering to avoid collisions, and explicit `-y` overwrite behavior.
- **Factory Management:** Exposed factory listing, basic formatting checks, shared `NOTIFYDIRECTORY` detection, ZIP backups, sanitized exports (individual files or ZIP), and imports through the CLI. Imports rename colliding factory filenames instead of replacing existing factories.

### Fixed
- **Factory Backup Completeness:** Corrected factory selection so names containing periods (such as `5.1-to-6ch_discrete-MultiOutput` and `XDCamHD422-29.97-MXF`) are included in backups. Previously, a suffix-based filter silently excluded them.

### Tested / Notes
- Verified real HEVC NVENC conversion through both the operations library and CLI, including repeated runs with numbered outputs and explicit overwrite.
- Verified listing 78 factories, basic integrity checks, duplicate-directory checks, individual and ZIP exports, and a complete ZIP backup of all 78 factories.
- Verified importing an exported factory with automatic collision renaming (`-import`). Multi-output factory execution remains outside the initial CLI `run` implementation.

## [1.1.68-dev] - 2026-11-16
- Fixed a longstanding FreeFactoryQt crash triggered when an SRT caller disconnects. FFmpeg exits with an I/O error, causing premature QThread cleanup due to a conflicting finished signal. Restored proper thread lifecycle handling.

## [1.1.67-dev] - 2026-11-15

### Changed
- **Streaming/Recording Command Builders:** Consolidated live input argument generation in `core.py` through a shared helper used by both streaming and recording commands, reducing duplicated logic.
- **Streaming Worker Cleanup:** Simplified `ffstreaming.py` by removing obsolete streaming command construction and legacy start/stop helpers. Stream commands continue to be built by `core.py`; the module now focuses on worker/process lifecycle management.
- **Command Preview:** Updated the alpha GUI's Generate Command path to preview Stream, Record, and Stream + Record modes using the corresponding core command builders. This was not working correctly in previous versions.

### Fixed
- **Stop All:** Corrected delayed display of the “All streams stopped” log message by deferring the GUI update with `QTimer.singleShot(0, ...)`. Also clear both active-stream tracking maps and bound subprocess termination waits with a kill fallback.
- **Recording Input Selection:** Removed hardcoded PulseAudio (`-f pulse -i default`) input from both the alpha GUI's recording launch path and its recording command preview. RTSP sources with embedded audio no longer receive an unintended second input.
- **Recording Preview Consistency:** Verified that the generated recording command matches the command launched by the Record button, aside from the resolved FFmpeg executable path.

### Tested / Notes
- Verified SRT and RTMP streaming, including multiple-stream start/stop behavior and playback in VLC.
- Verified GUI recording from an RTSP camera to MP4 using H.264 video and AAC audio. 
- Confirmed that `ffrecording.py` has no static Python import references in the searched source tree, so it has been removed.

## [1.1.66-dev] - 2026-11-08

- **Factory Builder Output Redesign:** Reorganized the Output section into four dedicated tabs:
  - **Final Output and Dropbox** — Output format, stream controls, multi-output configuration, and drag-and-drop media conversion.
  - **Manual Options** — Manual FFmpeg input and output arguments.
  - **Timing Controls** — Start Offset, Encode Length, Timecode Mode, Start Timecode, and GOP Timecode.
  - **Factory Management** — FreeFactory Notify service permissions and file operations.

- **Timecode Controls:** Relocated Timecode Mode, Start Timecode, and GOP Timecode from Video Advanced → GOP / Frame Control to Output → Timing Controls. Existing widget names and functionality were preserved, requiring no changes to the underlying timecode processing code.

- **Manual Options Improvements:**
  - Replaced the single-line `QLineEdit` controls with multiline `QPlainTextEdit` editors, allowing long FFmpeg argument strings to wrap automatically and remain visible.
  - Added support for manually entered line breaks. Newlines are normalized to spaces when saving factories, preserving compatibility with the existing factory file format.
  - Updated factory save, load, and clearing routines to support the new editors.
  - Improved the explanatory text and warnings describing manual FFmpeg options and automatic input generation.

- **Factory Management:** Reorganized Notify service settings into two clearly labeled sections: **Allow Service to run Factory** and **Allow Service File Operations**. These settings remain exclusive to FreeFactory Notify.

- **UI Cleanup:** Improved the organization and readability of the Factory Builder without increasing the application's overall window dimensions or changing existing factory file keys.

## [1.1.65-dev] - 2026-09-12
 - Finally added code for the Default Outpath Dialog in Global Settings. Not sure how that got overlooked. 

## [1.1.64-dev] - 2026-07-30
 - While this was something not on the todo list, I had to fix it: The **FFMpeg Help** tab has been re-written and works much better now including search, which had been disabled since day one. This has always annoyed me as I use the built in FFMpeg help feature a lot.

## [1.1.63-dev] - 2026-07-13
 - FreeFactory now automatically writes the current creation timestamp (`creation_time`) to supported output containers such as MXF, MP4, and MOV. This eliminates missing or zero-valued creation dates that FFmpeg does not populate by default, resulting in more complete and professional output metadata.


## [1.1.62-dev] - 2026-07-12
 - Added MPV Flags (mpeg flags) to Flags Builder.

 
## [1.1.61-dev] - 2026-07-05
 - Added checkbox for GOP Timecode.

 
## [1.1.60-dev] - 2026-06-27
 - Added **Timecode Mode** and **Start Timecode** controls to the **Advanced Video** tab. Timecode Mode provides three options: **Default**, **DF (Drop Frame)**, and **NDF (Non-Drop Frame)**. Selecting DF or NDF automatically formats the Start Timecode field using the appropriate separator (semicolon or colon) and allows the starting timecode to be customized.
 - By default, FFmpeg writes MXF files using **Non-Drop Frame (NDF)** timecode unless the `-timecode` option is specified. This can cause compatibility issues with some professional broadcast playout systems that expect **Drop Frame (DF)** timecode. The new Timecode controls allow this behavior to be overridden without using **Manual Output Options**.
 - Timecode is stored as container metadata and can therefore be modified without re-encoding the video or audio. When used with **Video Copy** (`-c:v copy`) and **Audio Copy** (`-c:a copy`), FreeFactory can update the starting timecode by remuxing the file, producing an almost instantaneous conversion with no loss of quality.


## [1.1.59-dev] - 2026-06-25
 - Removed a really annoying tooltip that kept appearing on empty spaces in the UI. 

## [1.1.58-dev] - 2026-06-19
 - Added a New Factory dialog that prompts for Factory Filename, Output Directory, and optional Description when creating a new Factory.
 - Added validation to the New Factory dialog to prevent creation of Factories with missing required information.
 - Added a Default Output Path setting to Global Settings. New Factories now automatically use this path as the default Output Directory.
 - Fixed New Factory clearing behavior. Factory reset operations are now scoped to the Factory Builder and Stream/Record Manager tabs and no longer clear settings on the Global Settings tab.
 - Assigned object names to the main application tabs to support scoped UI operations and improve future maintainability.

## [1.1.57-dev] - 2026-06-10
 - Added a confirmation dialog before deleting a Factory to prevent accidental deletions.
 - FreeFactoryConversion.py now provides enhanced logging including Factory name, path, modification date/time, file size, and SHA256 checksum. These additions make it much easier to determine exactly which Factory version processed a file when troubleshooting or auditing conversions.


## [1.1.55-dev] - 2026-06-04
 - Fixed automatic loudnorm processing when audio was already within tolerance. Previously, some commercials could be analyzed and marked as successful, but the actual render/conversion was skipped. Files within tolerance now render normally without loudnorm correction.
 
 
## [1.1.54-dev] - 2026-06-01
 - Fixed broken -minrate/-maxrate due to bad indention.
 - Changed -dc to -intra_dc_precision as dc is deprecated. 

 
## [1.1.52-dev] - 2026-05-30
 - Discovered that RPM-packaged installs cannot write factories under `/opt/FreeFactory/Factories`. Factory and configuration storage is being reworked to use XDG-style user-writable locations under `~/.config/FreeFactory` and `~/.local/share/FreeFactory`. This should be fully resolved in the next update.
 - The Default Factories Directory browser in Global Settings can now access hidden directories such as `~/.local` and `~/.config`.
 - Made several cosmetic improvements to the Factory Builder tab, including clearer factory action buttons.


## [1.1.51-dev] - 2026-05-23
 - Added automatic PyQt6 version detection.
 - If PyQt6 <= v6.6 is detected, FreeFactoryQT will automatically load the compatibility UI file (FreeFactory-tabs-compat.ui).
 - Using the -u|-ui|--ui flags overrides automatic UI selection.
 

## [1.1.50-dev] - 2026-05-23
 - Added new make_ui_compat.py utility to convert the .ui files for older Qt6/PyQt6 Designer. 
 - Fix Preview crash when Analysis Reports are enabled.
 - Added CRF (Constant Rate Factor) support to the Video tab.
 - Added **Factory Summary** bar at the bottom of the Factory Builder tab.


## [1.1.44-dev unreleased] - 2026-05-14
- **Addressed Campatibility issue between PyQt6 v6.6 and v6.10+**
 - Added command line option to load a different UI file (-u, -ui, --ui all work).
 - Now includes a compat .ui file (FreeFactory-tabs-compat.ui)
 - At this point, only the alpha FreeFactory file, main_ui_cleanup.py is updated. Please test and once confirmed working, I will push these changes to main.py.
 
## [1.1.43-dev unreleased] - 2026-05-10
### Fixed
- **Notify Service / Packaging**
  - Fixed a major RPM/COPR packaging issue where Global Settings attempted to rewrite:
    `/opt/FreeFactory/bin/FreeFactoryNotifyRunner.sh`
    which fails on packaged installs because the file is root-owned.
  - `FreeFactoryNotifyRunner.sh` is now intended to become a static/read-only script.
  - Notify folders are now read dynamically from `~/.freefactoryrc` instead of regenerating the runner script.
  - Hardened `FreeFactoryNotify.sh` parsing and validation for `AppleDelaySeconds`.

### Added
- **Audio Loudness Analysis / Normalization**
  - Added fully working two-pass FFmpeg `loudnorm` support.
  - Added automatic loudness analysis with measured-value second-pass correction.
  - Added tolerance-based smart rendering:
    - files already within tolerance are skipped automatically.
  - Added batch-safe logging output for future CSV/report generation.
  - Added support for report-only analysis mode.
  - Added support for `volumedetect` analysis reports.

### Improved
- **Audio Processing**
  - Improved loudnorm defaults and testing workflows for music and broadcast PCM sources.
  - Verified proper operation through:
    - GUI rendering
    - dropZone processing
    - FreeFactoryNotify.sh
    - FreeFactoryConversion.py daemon processing

## [1.1.42-dev unreleased] - 2026-05-10

### Added
- Initial implementation of audio analysis framework.
- Added early `loudnorm` integration and report generation support.
- Added initial `volumedetect` analysis support.

## [1.1.41-dev unreleased] 2026-05-06

- BUG FIX: Added the support in core.py for missing Aspect Ratio flag. The widget was there, but the code was missing so it didn't do anything. 
- Added code support for the new audio and video analysis features.


## [1.1.40-dev unreleased] 2026-05-01

- Added new widgets to support audio and video analysis.

## [1.1.39-dev unreleased] 2026-03-23

- Added a few new factories to normalize audio in LUFS.

## [1.1.38-dev unreleased] - 2025-12-27

- Rearranged flags to advanced section in dictionary. Added early Piper support.

## [1.1.37-dev] - 2025-10-10

- Add movflags builder support (under Flags Builder tab). All flags (flags, flags2, fflags, movflags have tooltips from the FFmpeg help.


## [1.1.36-dev] - 2025-10-01

- Various small fixes.


## [1.1.35-dev] - 2025-09-24

### Bug Fix
- **Delete Factory**
  - Deleting a factory was not clearing all fields. Fixed.
  

## [1.1.34-dev] - 2025-09-22

### Added
- **FFlags**
  - Added FFlags to the Video Advanced Flags Builders tab.
    - Further expanded flag options.


## [1.1.33-dev] - 2025-09-21

### Bug Fix
- **UI**
  - Bug Fix **ComboBoxes data cleared when clicking New Factory**
    - By making the newer comboboxes editable, then locking them from manual input, it makes clearing them so much easier. Before doing this fix, all comboboxes were being completely cleared which was very bad.

## [1.1.32-dev] - 2025-09-20

### Added
- **UI**
  - New **Added Constant Frame Rate**
    This is a checkbox below the Frame Rate selector. CheckBox is ghosted if no frame rate is selected. This uses the newer FFmpeg flag "-fps_mode:v cfr" so later versions of FFmpeg are required.


## [1.1.31-dev] - 2025-09-18

### Added
- **UI**
  - New **All Video Advanced now working** 
    DC, Qmin & Qmax now working in Video Advanced. Swapped from QSpinBoxes to QLineEdits.

    
## [1.1.30-dev] - 2025-09-17

### Added
- **UI**
  - New **Most of Video Advanced now working** 
    Color / HDR tab now fully functional. Standards / Field tab now fully functional. DC, Qmin & Qmax moved to DepPage until I can map it out in a more sensible manner.
  - Fixed bug where default factory always showed the first item in the list (if not set) but then saving Globals would make that first item the default. Fixed by forcing a blank field in the first register.
  - Added button to select the Factories directory intead of manually typing it in.

## [1.1.27-dev] - 2025-09-16

### Added
- **UI**
  - New **Multi-Output Support** 
    This adds a checkbox to the Factory Builder tab allowing for creating multiple output files. One example of using mode this would be to convert a 5.1 multi-channel audio file into 6 discrete .wav files.
  - Started adding support for Sidecar Subtitles and eia608_to_smpte436m bitstream filter functionality (The latter requires FFmpeg v8.x).

## [1.1.26-dev] - 2025-09-13

### Added
- **UI**
  - New **Flags Builders tab** 
    This add a checkbox based constructor set to build flags for both -flags and -flags2. All available FFmpeg flags|flags2 are included.

### Notes
- These UI refinements are aimed at better usability and flexibility.

## [1.1.25-dev] - 2025-09-12

### Added
- **UI**
  - New **Timing Controls** group box: consolidated **Start Offset (-ss)** and **Encode Length (-t)** into one section for clarity and ease of use.
  - Added **Advanced Video** tab with four subtabs:
    - **GOP / Frame**
    - **Color / HDR**
    - **Standards / Fields**
    - **Flags Builder**
  - Navigation arrows implemented for stacked pages (later replaced with subtabs).
  - Tooltips for all main tabs and advanced subtabs.
  - **Global Settings**
  - Font size control for the FFmpeg Help window (`HelpFontSize` in `.freefactoryrc`).

### Changed
- **UI Layout**
  - Reorganized major sections into `Video`, `Audio`, and `Video Advanced` tabs (previously grouped in a single crowded view).
  - Moved **Video Advanced** tab to the end for more natural navigation flow.
  - Grouped widgets consistently with their labels to simplify layout movement and improve alignment.
- **Core**
  - Added support for `REMOVEA53CC` factory key: if enabled and codec is compatible (mpeg2video, libx264, hevc), injects `-a53cc 0` into the FFmpeg command.
  - Normalized handling of boolean factory values (accepts `true`, `1`, `yes`).

### Fixed
- **Ghosting/Clearing**
  - Updated `_clear_value()` to handle `QCheckBox` correctly: checkboxes are now only unchecked, not stripped of their text.

### Notes
- These UI refinements are aimed at better usability and preparing for upcoming Sidecar subtitle and Recording feature work.


## [1.1.16-dev] - 2025-09-06

### Added
- **Factories**
  - `ClientConversionHQ-VAAPI_264` (VAAPI-powered H.264 preset)
  - `SpeedupVideo` (time-compression utility)
- **App/Packaging**
  - `bin/version.py` (tracks `__version__ = "1.1.16-dev"`)
  - `FreeFactoryQT.desktop` launcher
- **Docs**
  - Updated `docs/FreeFactoryQT-Documentation.odt/.pdf`

### Changed
- **Factory renames**
  - `AudioHD-2-flac_88200` → `AudioHD-2-wav_32-88200`
  - `ClientConversion` → `ClientConversion-720P`
  - `ClientConversionHQ-HVEC-265` → `ClientConversion-HVEC-1530P`
  - `ClientConversionHQ` → `ClientConversionHQ-1080`
  - `LiveAVStream_FileTest_Audio` → `LiveAVStream_AudioFile`
  - `LiveAVStream_Desktop` → `LiveAVStream_VideoFile`
- **Core/UI**
  - Large internal updates across `main_ui_cleanup.py`, `core.py`, `ffstreaming.py`, `FactoryTools.py`, and `FreeFactory-tabs.ui` (refactors & stability; no intentional breaking changes).
- **Permissions**
  - Normalized executable bits (`0755`) on scripts and desktop files in `bin/`.
- **Repo hygiene**
  - Expanded `.gitignore` for local clutter (e.g., `export/`, `*-bak`, `*.bak`).

### Removed
- **Factories** (deprecated/duplicates)
  - `ClientConversionHQ-HVEC-265-1080`, `HDAudio-2-flac_88200`, `HQ-NVENC264`,
    `LiveAVStream_FileTest`, `MythTVConversion`, `Omninon-with-Subs`,
    `PhotoConversion`, `Testing-AllFieldsFilledOut2`, `WDTV-Captions`
- Obsolete backup artifact: `bin/migrate_factories.py-bak`

### Notes
- This is a development snapshot. Tag as `v1.1.16-dev` if you need a reproducible checkpoint.

## [1.1.15] - Unreleased

### Added
- **Recording pipeline (foundations)**
  - **Single-source audio rule**: The recording path now treats audio as a *single source* by design (EmbeddedOnly, PulseOnly, BothMix, None). We always emit explicit `-map` lines so duplicate audio tracks don’t sneak into the command.
  - **Mute mode**: Clean `-an` path when no audio is desired.
  - **x11grab inputs**: Display, geometry/region, and framerate surfaced as first-class input knobs.
  - **v4l2 inputs (webcams/capture cards)**: Device, framerate, `-video_size`, and **input** format (`-input_format` e.g., `mjpeg`, `yuyv422`), plus optional buffering knobs (thread queue size, `-rtbufsize`) for flaky USB cams.
  - **Heuristic defaults** (can be overridden): x11grab defaults to Pulse audio; v4l2 defaults to the camera’s own audio device (if one is specified).
- **Codec “copy” UX (popup-free)**  
  Selecting **VideoCodec=copy** or **AudioCodec=copy** now *clears and ghosts* conflicting widgets **and their labels** (using `l_<WidgetName>` convention). During factory load, values aren’t cleared—only ghosted to reflect state.

### Changed
- **Explicit stream mapping**  
  The recorder/builder always emits `-map` for video/audio, preventing ffmpeg from auto-adding an extra audio track. This is the main antidote to the earlier “two audios in the CMD” issue.
- **Signal wiring simplified (PyQt6-safe)**  
  Removed `textActivated` branch and PyQt5-style overloads. We now wire a single, idempotent handler via `currentTextChanged`, avoiding double-fires and KeyError on `[str]` overloads.
- **Copy-lock configuration**  
  Introduced module-level lists `VIDEO_COPY_WIDGETS` / `AUDIO_COPY_WIDGETS` to declare which widgets are affected by copy mode; labels auto-ghost via the `l_` prefix. Easier maintenance as the UI evolves.

### Fixed
- **Double audio in recordings**  
  Commands could previously include both Pulse and embedded camera audio. With explicit mapping and a single-source rule, only the intended track is recorded (unless an explicit mix is requested in the future).
- **Programmatic load stability**  
  Factory selection now blocks signals while populating fields; all widgets fill correctly, and copy-mode ghosting is applied once at the end—no clearing during loads.
- **PyQt6 signal mismatch**  
  Removed `currentIndexChanged[str]` usage to eliminate `KeyError: 'there is no matching overloaded signal'`.
- **Name scoping for copy-lists**  
  `VIDEO_COPY_WIDGETS`/`AUDIO_COPY_WIDGETS` defined at module scope so helpers can reference them reliably (no more `NameError`).

### Notes
- The “BothMix” mode (mixing Pulse + embedded to a single track via `-filter_complex amix`) is planned but not required for the single-source guarantee and is off by default.

---

## [1.1.1] - 2025-08-28

### Added
- **Factory Tools Updated**: Now includes batch import/export as both flat files or zipped. Local paths and filename keys within factories are removed automatically on export. If you need to retain these keys for in house use, just copy the needed factory file(s) to the new location or use the Backup feature. Import/Export is meant to used for sharing factories publically on the Internet. Not for backing up.
- **UI updates**
- **Menu**: Added Custom menu which contains "Add Factory to Stream Table" or use CTRL+INS. This simplifies having to select a Factory on the Builder tab, then click to the Streaming tab and click "Add Stream" there. Just use CTRL+INS, click the next streaming factory, repeat. Builds the list without changing tabs. (Largely untested and Experimental)

## [1.1.0] - 2025-08-26

### Added
- **Read files in real time**: checkbox `checkReadFilesRealTime` inserts `-re` before file-like inputs (video/audio).  
- **File pickers**: `AddStreamFile` and `AddAudioStreamFile` open a chooser, populate `streamInputVideo/Audio`, and auto-select `file` in the corresponding Force Format combo.
- **Status bar toasts** for streaming actions: started, stopped, finished, removed, and stop-all.
- **TTY restorer** on app exit to avoid needing `reset` in the shell (restores `stty`, cursor, and wrapping).

### Changed
- **Streaming tab now delegates** command assembly to `core.build_streaming_command(...)` (UI no longer crafts input flags).
- **New Factory reset simplified**: clears all `QLineEdit`s, safe-resets Force-Format combos (without nuking items), and forces **Mode → Off** (`StreamMgrMode.setCurrentIndex(0)`).
- **Manual input pre-options** are injected only for *capture* inputs (not for file/concat inputs).
- **Audio Force Format presets** include `file` (explicit audio-from-file path).

### Fixed
- **Row-scoped Stop**: per-row `row_uid` mapping ensures Stop affects the correct worker (no more “row 1 stops row 2”).
- **Start All** reuses the single-row start path, so status progresses **Starting… → Live** reliably.
- **Force-Format combos** no longer lose their items on reset (we stopped calling `.clear()` on `QComboBox`).
- **File inputs**: removed erroneous `-f file` and input queue flags; `-re` is placed right before the file’s `-i`.
- **Playlist groundwork**: treat `concat` as file-like (no TQS; eligible for `-re`), enabling text-file playlists.
- **`UnboundLocalError` in `core.add_input()`** fixed by switching to `cmd.extend(...)` inside the helper.

### Notes
- If an RTMP endpoint rejects audio-only streams, pair audio with a tiny black video (`lavfi color=black`) and add `-shortest` to stop when audio ends.
- “Add Stream” global shortcut was explored but deferred; menu-based action works if needed. Select Factory LiveAVStream_AudioFile for an example of this.
