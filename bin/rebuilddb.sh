#!/usr/bin/env bash
set -Eeuo pipefail
umask 002

# Overrides allow a test rebuild without touching the installed database.
SCRIPT_DIR=${SCRIPT_DIR:-/opt/FreeFactory/database}
DB=${DB:-/var/lib/freefactory/ffmpeg_options.db}
FFMPEG=${FFMPEG:-ffmpeg}
PYTHON=${PYTHON:-python3}
DB=$(realpath -m -- "$DB")
DB_DIR=$(dirname -- "$DB")
LOG_DIR=${LOG_DIR:-$DB_DIR/logs}
mkdir -p -- "$DB_DIR" "$LOG_DIR"
LOG=$(mktemp "$LOG_DIR/rebuild-$(date +%Y%m%d-%H%M%S)-XXXXXX.log")
chmod 664 "$LOG"
# Keep pipeline status: a failed stage must never publish its database.
run_rebuild() (
    set -Eeuo pipefail
    work=''
    trap 'rc=$?; if [[ -n "$work" ]]; then rm -rf -- "$work"; fi; if (( rc != 0 )); then echo "ERROR: rebuild failed; production database not replaced." >&2; fi' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    exec 9>"$DB.rebuild.lock"
    flock -n 9 || { echo 'Another rebuild is running.' >&2; exit 1; }
    stages=(ffmpeg_db_builder.py populate_encoders.py populate_encoder_options.py populate_muxers_info.py populate_muxer_options.py populate_filter_options.py populate_bsf_options.py populate_global_options.py populate_muxer_compat.py populate_presets_profiles.py)
    for script in "${stages[@]}"; do
        [[ -r "$SCRIPT_DIR/$script" ]] || { echo "Missing: $SCRIPT_DIR/$script" >&2; exit 1; }
    done
    command -v "$PYTHON" >/dev/null
    FFMPEG=$(command -v "$FFMPEG")
    FFMPEG=$(realpath -- "$FFMPEG")
    echo "Rebuild started: $(date -Is)"
    echo "Database: $DB"
    "$FFMPEG" -version
    # Do not replace a database with active SQLite sidecar files.
    for suffix in -wal -shm -journal; do
        [[ ! -e "$DB$suffix" ]] || { echo "SQLite sidecar exists: $DB$suffix; close database users first." >&2; exit 1; }
    done
    if [[ -f "$DB" ]]; then
        backup=$(mktemp "${DB%.db}.backup-$(date +%Y%m%d-%H%M%S)-XXXXXX.db")
        cp -p -- "$DB" "$backup"
        echo "Backup: $backup"
    fi
    work=$(mktemp -d "$DB_DIR/.rebuild-XXXXXX")
    temp_db="$work/ffmpeg_options.db"
    for i in "${!stages[@]}"; do
        echo "=== Stage $((i+1))/${#stages[@]}: ${stages[i]} ==="
        "$PYTHON" -u "$SCRIPT_DIR/${stages[i]}" --db "$temp_db" --ffmpeg "$FFMPEG"
    done
    "$PYTHON" - "$temp_db" <<'PY'
import sqlite3, sys
from contextlib import closing
with closing(sqlite3.connect(sys.argv[1])) as db:
    tables = 'codecs encoders filters muxers bitstream_filters pixel_formats ffmpeg_build_info encoder_capabilities encoder_options encoder_option_values muxers_info muxer_options muxer_option_values filter_options filter_option_values bsf_options bsf_option_values global_options global_option_values muxer_compatibility encoder_option_provenance'.split()
    for table in tables:
        count = db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
        if not count and table != 'encoder_option_provenance':
            raise RuntimeError(f'Empty table: {table}')
        print(f'{table}: {count}')
    for parent, child in [('encoders', 'encoder_capabilities'), ('muxers', 'muxers_info')]:
        if db.execute(f'SELECT count(*) FROM {parent}').fetchone() != db.execute(f'SELECT count(*) FROM {child}').fetchone():
            raise RuntimeError(f'Incomplete {child}')
    expected = db.execute('SELECT (SELECT count(*) FROM muxers) * (SELECT count(*) FROM codecs)').fetchone()[0]
    actual = db.execute('SELECT count(*) FROM muxer_compatibility').fetchone()[0]
    if actual != expected:
        raise RuntimeError(f'Incomplete muxer compatibility: {actual}/{expected}')
    for status, label in [(1, 'Supported'), (0, 'Unsupported'), (-1, 'Unknown')]:
        count = db.execute('SELECT count(*) FROM muxer_compatibility WHERE compatible = ?', (status,)).fetchone()[0]
        print(f'{label}: {count}')
    db.execute('ANALYZE')
    db.commit()
    db.execute('VACUUM')
    if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or db.execute('PRAGMA foreign_key_check').fetchall():
        raise RuntimeError('Database validation failed')
    print('SQLite validation passed.')
PY
    for suffix in -wal -shm -journal; do
        [[ ! -e "$DB$suffix" && ! -e "$temp_db$suffix" ]] || { echo 'SQLite sidecar detected; refusing replacement.' >&2; exit 1; }
    done
    chmod 664 "$temp_db"
    mv -fT -- "$temp_db" "$DB"
    echo "SUCCESS: database rebuilt: $DB"
)
# Do not invoke the function in an if/|| context: that disables Bash errexit.
run_rebuild 2>&1 | tee "$LOG"
echo "Log: $LOG"
