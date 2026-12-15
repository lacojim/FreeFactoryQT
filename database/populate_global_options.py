#!/usr/bin/env python3
"""Stage 8: collect shared codec and format AVOptions and named values."""
import argparse
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from contextlib import closing
from ffmpeg_db_builder import DEFAULT_DB, run_ffmpeg
from populate_encoder_options import parse_options

SECTIONS = {'AVCodecContext AVOptions:', 'AVFormatContext AVOptions:',
            'AVIOContext AVOptions:'}


def collect(output):
    blocks = {}
    section = None
    for line in output.splitlines():
        if line and not line[0].isspace():
            section = line.strip() if line.strip() in SECTIONS else None
            if section:
                if section in blocks:
                    raise ValueError(f'Duplicate section: {section}')
                blocks[section] = [line]
        elif section:
            blocks[section].append(line)
    required = {'AVCodecContext AVOptions:', 'AVFormatContext AVOptions:'}
    if not required <= blocks.keys():
        raise ValueError(f'Missing sections: {required - blocks.keys()}')
    options, values = [], []
    for section, lines in blocks.items():
        opts, vals = parse_options('\n'.join(lines))
        options.extend(opts)
        values.extend(vals)
    options = list(dict.fromkeys(options))
    values = list(dict.fromkeys(values))
    for option in ('flags', 'flags2', 'fflags'):
        if not any(row[1] == option for row in options) or not any(row[1] == option for row in values):
            raise ValueError(f'Missing option or named values: {option}')
    return options, values


def populate(db, executable=None):
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=rw', uri=True)) as conn:
        conn.execute('PRAGMA foreign_keys=ON')
        info = conn.execute('SELECT executable, build_output FROM ffmpeg_build_info WHERE id=1').fetchone()
        if not info:
            raise ValueError('Missing Stage 1 build information')
        executable = executable or info[0]
        if run_ffmpeg(executable, '-version') != info[1]:
            raise ValueError('FFmpeg build differs from Stage 1; rebuild Stage 1 first')
        options, values = collect(run_ffmpeg(executable, '-hide_banner', '-h', 'full'))
        with conn:
            conn.execute('BEGIN')
            conn.execute('''CREATE TABLE IF NOT EXISTS global_options (
                section TEXT NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL,
                flags TEXT NOT NULL, default_value TEXT, minimum TEXT, maximum TEXT,
                description TEXT NOT NULL, PRIMARY KEY(section, name))''')
            conn.execute('''CREATE TABLE IF NOT EXISTS global_option_values (
                section TEXT NOT NULL, option_name TEXT NOT NULL, name TEXT NOT NULL,
                value TEXT, flags TEXT NOT NULL, description TEXT NOT NULL,
                PRIMARY KEY(section, option_name, name),
                FOREIGN KEY(section, option_name) REFERENCES global_options(section, name) ON DELETE CASCADE)''')
            conn.execute('DELETE FROM global_option_values')
            conn.execute('DELETE FROM global_options')
            conn.executemany('INSERT INTO global_options VALUES (?,?,?,?,?,?,?,?)', options)
            conn.executemany('INSERT INTO global_option_values VALUES (?,?,?,?,?,?)', values)
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Database validation failed')
        print(f'global_options: {len(options)}')
        print(f'global_option_values: {len(values)}')
        print(f'Stage 8 complete: {db}')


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
