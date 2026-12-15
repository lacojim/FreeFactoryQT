#!/usr/bin/env python3
"""Stage 6: collect filter-specific AVOptions and named values."""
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
        names = [r[0] for r in conn.execute('SELECT name FROM filters ORDER BY name')]
        if not names:
            raise ValueError('No filters in Stage 1 catalog')
        options, values = [], []
        for name in names:
            output = run_ffmpeg(executable, '-hide_banner', '-h', f'filter={name}')
            if not re.search(r'^Filter\s+' + re.escape(name) + r'(?:\s|$)', output, re.M):
                raise ValueError(f'Unexpected filter help for {name}')
            try:
                # Normalize filter option lines to the shared parser's syntax.
                normalized = re.sub(r'^(\s+)([\w-]+)(\s+<[^>]+>\s+)', r'\1-\2\3', output, flags=re.M)
                opts, vals = parse_options(normalized)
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
            conn.execute('''CREATE TABLE IF NOT EXISTS filter_options (
                filter TEXT NOT NULL REFERENCES filters(name) ON DELETE CASCADE,
                section TEXT NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL,
                flags TEXT NOT NULL, default_value TEXT, minimum TEXT, maximum TEXT,
                description TEXT NOT NULL, PRIMARY KEY(filter, section, name))''')
            conn.execute('''CREATE TABLE IF NOT EXISTS filter_option_values (
                filter TEXT NOT NULL, section TEXT NOT NULL, option_name TEXT NOT NULL,
                name TEXT NOT NULL, value TEXT, flags TEXT NOT NULL,
                description TEXT NOT NULL, PRIMARY KEY(filter, section, option_name, name),
                FOREIGN KEY(filter, section, option_name) REFERENCES filter_options(filter, section, name) ON DELETE CASCADE)''')
            conn.execute('DELETE FROM filter_option_values')
            conn.execute('DELETE FROM filter_options')
            conn.executemany('INSERT INTO filter_options VALUES (?,?,?,?,?,?,?,?,?)', options)
            conn.executemany('INSERT INTO filter_option_values VALUES (?,?,?,?,?,?,?)', values)
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Database validation failed')
        print(f'filter_options: {len(options)}')
        print(f'filter_option_values: {len(values)}')
        print(f'Stage 6 complete: {db}')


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
