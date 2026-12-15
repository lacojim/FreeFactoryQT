#!/usr/bin/env python3
"""Stage 7: collect bitstream filter-specific AVOptions and named values."""
import argparse
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from contextlib import closing
from ffmpeg_db_builder import DEFAULT_DB, run_ffmpeg

from populate_encoder_options import parse_options


def populate(db, executable=None):
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=rw', uri=True)) as conn:
        conn.execute('PRAGMA foreign_keys=ON')
        info = conn.execute('SELECT executable, build_output FROM ffmpeg_build_info WHERE id=1').fetchone()
        if not info:
            raise ValueError('Missing Stage 1 build information')
        executable = executable or info[0]
        if run_ffmpeg(executable, '-version') != info[1]:
            raise ValueError('FFmpeg build differs from Stage 1; rebuild Stage 1 first')
        names = [r[0] for r in conn.execute('SELECT name FROM bitstream_filters ORDER BY name')]
        if not names:
            raise ValueError('No bitstream filters in Stage 1 catalog')
        options, values = [], []
        for name in names:
            output = run_ffmpeg(executable, '-hide_banner', '-h', f'bsf={name}')
            if not re.search(r'^Bit stream filter\s+' + re.escape(name) + r'(?:\s|$)', output, re.M):
                raise ValueError(f'Unexpected bitstream filter help for {name}')
            try:
                opts, vals = parse_options(output)
            except ValueError as exc:
                raise ValueError(f'{name}: {exc}') from exc
            options.extend((name, *row) for row in opts)
            values.extend((name, *row) for row in vals)
        if not options or not values:
            raise ValueError('No options or named values parsed')
        original_count = len(values)
        values = list(dict.fromkeys(values))
        print(f"Removed {original_count - len(values)} duplicate values.")
        with conn:
            conn.execute('BEGIN')
            conn.execute('''CREATE TABLE IF NOT EXISTS bsf_options (
                bsf TEXT NOT NULL REFERENCES bitstream_filters(name) ON DELETE CASCADE,
                section TEXT NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL,
                flags TEXT NOT NULL, default_value TEXT, minimum TEXT, maximum TEXT,
                description TEXT NOT NULL, PRIMARY KEY(bsf, section, name))''')
            conn.execute('''CREATE TABLE IF NOT EXISTS bsf_option_values (
                bsf TEXT NOT NULL, section TEXT NOT NULL, option_name TEXT NOT NULL,
                name TEXT NOT NULL, value TEXT, flags TEXT NOT NULL,
                description TEXT NOT NULL, PRIMARY KEY(bsf, section, option_name, name),
                FOREIGN KEY(bsf, section, option_name) REFERENCES bsf_options(bsf, section, name) ON DELETE CASCADE)''')
            conn.execute('DELETE FROM bsf_option_values')
            conn.execute('DELETE FROM bsf_options')
            conn.executemany('INSERT INTO bsf_options VALUES (?,?,?,?,?,?,?,?,?)', options)
            conn.executemany('INSERT INTO bsf_option_values VALUES (?,?,?,?,?,?,?)', values)
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Database validation failed')
        print(f'bsf_options: {len(options)}')
        print(f'bsf_option_values: {len(values)}')
        print(f'Stage 7 complete: {db}')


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
