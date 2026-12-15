FreeFactory FFmpeg Database
==========================

The FreeFactory FFmpeg database is a SQLite3 database generated from the
FFmpeg installation on your system. It contains codecs, encoders, muxers,
filters, bitstream filters, pixel formats, capabilities, AVOptions, named
option values, presets, profiles and muxer/codec compatibility information.

The database is now actively used by FreeFactoryQt to populate encoder
presets and profiles and the five interactive Flag Builders (Flags, Flags2,
MovFlags, FFlags and MPVFlags). These replace hardcoded option lists and
allow the available choices to reflect the installed FFmpeg build.

Future development will expand database usage to other GUI controls,
including dynamic filter management and compatibility-aware option selection.

The database is entirely regenerable and contains no user Factories or
irreplaceable user data. The schema currently contains 21 tables. A complete
rebuild using our FFmpeg 9.1 development installation produces over 120,000
records and takes approximately three minutes on a Ryzen 7 2700 system.
Actual results and rebuild times depend on the installed FFmpeg build.

Database Management
-------------------

FreeFactoryQt checks the database at startup. If the database is missing,
invalid or lacks required data, a successful rebuild is required before
normal startup can continue. If the configured FFmpeg build differs from
that recorded in the database, a rebuild is recommended.

The FFmpeg Database Management section in the Global tab displays the
current database status and provides Rebuild Database and View Rebuild Log
buttons. Rebuilding displays live progress in a modal dialog. Once a
successful first-run rebuild is complete, closing the dialog allows normal
startup to continue.

Installed locations:

  /opt/FreeFactory/database/             Python database builder scripts
  /opt/FreeFactory/bin/rebuilddb.sh       Master rebuild script
  /var/lib/freefactory/ffmpeg_options.db  Shared SQLite3 database
  /var/lib/freefactory/                  Timestamped database backups
  /var/lib/freefactory/logs/             Rebuild logs

The shared data and log directories should be owned by root:freefactory
with mode 2775. The database and new rebuild logs are group writable.
Users authorized to rebuild the shared database must be members of the
freefactory group. If necessary, an administrator can add a user with:

  sudo usermod -aG freefactory "$USER"

Log out and back in to activate the new group membership, or use
'newgrp freefactory' and launch FreeFactory from that shell.

Database Rebuilding
-------------------

Rebuilds can be initiated from the GUI or from the command line:

  /opt/FreeFactory/bin/rebuilddb.sh

The command-line rebuild uses FFmpeg from PATH by default. To select a
specific FFmpeg executable:

  FFMPEG=/usr/local/bin/ffmpeg /opt/FreeFactory/bin/rebuilddb.sh

The GUI uses the FFmpeg executable configured in the Global tab.

The master script runs all ten Python stages automatically. It prevents
concurrent rebuilds using a lock, backs up the existing database, builds
into a temporary database, validates the results, and replaces the shared
database atomically only after successful completion. A failed rebuild
leaves the existing production database in place. Rebuild output is logged.

The scripts have been updated and tested with FFmpeg 9.1. Compatibility
with FFmpeg 7.x and 8.x remains to be tested. Available options depend on
FFmpeg's build configuration and installed libraries.

FFmpeg Database Tools
---------------------

The following scripts are executed in order by rebuilddb.sh:

1. ffmpeg_db_builder.py
   Creates the base database and populates codecs, encoders, filters,
   muxers, bitstream_filters, pixel_formats and ffmpeg_build_info.
   Records the FFmpeg build information for future version comparisons.

2. populate_encoders.py
   Populates encoder_capabilities, including supported pixel formats,
   frame rates, sample rates, sample formats, channel layouts and general
   and threading capabilities reported by FFmpeg.

3. populate_encoder_options.py
   Populates encoder_options and encoder_option_values. Provides the
   shared AVOption parser used by the other option collection scripts.

4. populate_muxers_info.py
   Populates muxers_info with container descriptions, extensions, MIME
   types and default codecs where reported by FFmpeg.

5. populate_muxer_options.py
   Populates muxer_options and muxer_option_values, including MOV flags.

6. populate_filter_options.py
   Populates filter_options and filter_option_values for audio, video
   and other FFmpeg filters.

7. populate_bsf_options.py
   Populates bsf_options and bsf_option_values for bitstream filters.

8. populate_global_options.py
   Populates global_options and global_option_values from the codec,
   format and AVIO context AVOptions, including global flag definitions.

9. populate_muxer_compat.py
   Populates muxer_compatibility using FFmpeg's shared-library API,
   avformat_query_codec(), rather than running thousands of generic test
   encodes. Compatibility is recorded as supported (1), unsupported (0)
   or unknown (-1), with the original return code retained where available.

   Unknown does not mean unsupported. Some muxers, notably MXF and MPEG-TS,
   do not provide definitive answers for many codecs through this API.
   Output devices may also be unavailable to the query API. A supported
   result does not guarantee that every combination of encoding parameters
   will be valid for that container.

10. populate_presets_profiles.py
    Supplements encoder presets and profiles when FFmpeg does not expose
    a complete list through its AVOptions. Uses available library headers,
    bundled fallback definitions and targeted validation encodes. Existing
    FFmpeg-provided choices are preserved. Supplemental option provenance
    is recorded in encoder_option_provenance.

    The x265-devel package is recommended but not required. On the tested
    FFmpeg 9.1 installation, the x265 header provides 23 validated profile
    choices compared with 19 using the bundled fallback definitions.
    Validation encodes confirm option acceptance, not necessarily exact
    bitstream profile conformance.

The previous populate_encoder_compat.py brute-force probe and its
compatibility_overrides.json file are no longer required by the rebuild
process. The new muxer/codec compatibility table has a different purpose
and does not attempt to guarantee arbitrary audio/video codec combinations.

Contributions
-------------

Database experts and FFmpeg developers are welcome to offer improvements,
particularly in option parsing, compatibility detection, validation and
support for additional FFmpeg versions.
