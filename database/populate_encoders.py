#!/usr/bin/env python3
"""Stage 2: populate encoder capabilities from the Stage 1 catalog."""
import argparse
import re
import sqlite3
import sys
import subprocess
from pathlib import Path
from contextlib import closing
from ffmpeg_db_builder import DEFAULT_DB, run_ffmpeg

FIELDS = {
    'General capabilities': 'capabilities',
    'Threading capabilities': 'threading',
    'Supported framerates': 'framerates',
    'Supported frame rates': 'framerates',
    'Supported pixel formats': 'pixel_formats',
    'Supported sample rates': 'sample_rates',
    'Supported sample formats': 'sample_formats',
    'Supported channel layouts': 'channel_layouts',
    'Supported hardware devices': 'hardware_devices',
}
COLUMNS = tuple(dict.fromkeys(FIELDS.values()))


def parse_encoder_help(name, output):
    if not re.search(r'^Encoder\s+' + re.escape(name) + r'\s+\[', output, re.M):
        raise ValueError(f'Unexpected encoder help for {name}')
    data = dict.fromkeys(COLUMNS)
    for line in output.splitlines():
        key, sep, value = line.strip().partition(':')
        if 'AVOptions' in key:
            break
        if sep and key in FIELDS:
            data[FIELDS[key]] = value.strip()
    if data['capabilities'] is None:
        raise ValueError(f'No general capabilities parsed for {name}')
    return (name, *(data[col] for col in COLUMNS))


def populate(db, executable=None):
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=rw', uri=True)) as conn:
        conn.execute('PRAGMA foreign_keys=ON')
        info = conn.execute('SELECT executable, build_output FROM ffmpeg_build_info WHERE id=1').fetchone()
        if not info:
            raise ValueError('Missing Stage 1 build information')
        executable = executable or info[0]
        if run_ffmpeg(executable, '-version') != info[1]:
            raise ValueError('FFmpeg build differs from Stage 1; rebuild Stage 1 first')
        names = [r[0] for r in conn.execute('SELECT name FROM encoders ORDER BY name')]
        if not names:
            raise ValueError('No encoders in Stage 1 catalog')
        rows = []
        for name in names:
            rows.append(parse_encoder_help(name, run_ffmpeg(executable, '-hide_banner', '-h', f'encoder={name}')))
        with conn:
            conn.execute('BEGIN')
            conn.execute('CREATE TABLE IF NOT EXISTS encoder_capabilities (encoder TEXT PRIMARY KEY REFERENCES encoders(name) ON DELETE CASCADE, ' + ', '.join(col + ' TEXT' for col in COLUMNS) + ')')
            conn.execute('DELETE FROM encoder_capabilities')
            conn.executemany('INSERT INTO encoder_capabilities (encoder, ' + ', '.join(COLUMNS) + ') VALUES (' + ','.join('?' for _ in range(len(COLUMNS)+1)) + ')', rows)
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Database validation failed')
        print(f'encoder_capabilities: {len(rows)}')
        print(f'Stage 2 complete: {db}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--ffmpeg', default=None)
    args = parser.parse_args()
    try:
        populate(args.db, args.ffmpeg)
    except (OSError, sqlite3.Error, subprocess.SubprocessError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
