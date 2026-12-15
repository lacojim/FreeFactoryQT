#!/usr/bin/env python3
"""Stage 3: collect encoder-specific AVOptions and named values."""
import argparse
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from contextlib import closing
from ffmpeg_db_builder import DEFAULT_DB, run_ffmpeg

OPTION = re.compile(r'^\s+-([\w-]+)\s+<([^>]+)>\s+([A-Z.]{6,})(?:\s+(.*))?$')
VALUE = re.compile(r'^\s+(\S+)\s+(-?(?:\d+|0[xX][0-9a-fA-F]+))\s+([A-Z.]{6,})(?:\s+(.*))?$')
NAME_ONLY = re.compile(r'^\s+(\S+)\s+([A-Z.]{6,})(?:\s+(.*))?$')
DEFAULT = re.compile(r'\s*\(default (.*?)\)\s*$')
RANGE = re.compile(r'\s*\(from (.*?) to (.*?)\)\s*$')


def parse_options(output):
    options, values = [], []
    section = current = None
    for line in output.splitlines():
        if line.strip().endswith('AVOptions:'):
            section = line.strip()[:-1]
            current = None
            continue
        if section is None or not line.strip():
            continue
        # Normalize FFmpeg array declarations while preserving their type.
        line = re.sub(r'\[<([^>]+)>\s*\]\s*', r'<\1[]> ', line)
        
        match = OPTION.fullmatch(line)
        if match:
            name, kind, flags, desc = match.groups()
            desc = (desc or '').strip()
            default = minimum = maximum = None
            m = DEFAULT.search(desc)
            if m:
                default = m[1]
                desc = desc[:m.start()].rstrip()
            m = RANGE.search(desc)
            if m:
                minimum, maximum = m.groups()
                desc = desc[:m.start()].rstrip()
            current = (section, name)
            options.append((*current, kind, flags, default, minimum, maximum, desc))
        elif current and (match := VALUE.fullmatch(line)):
            name, value, flags, desc = match.groups()
            values.append((*current, name, value, flags, (desc or '').strip()))
        elif current and (match := NAME_ONLY.fullmatch(line)):
            name, flags, desc = match.groups()
            values.append((*current, name, None, flags, (desc or '').strip()))
        elif line.lstrip().startswith('-') and '<' in line:
            raise ValueError(f'Unrecognized option: {line}')
        else:
            current = None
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
        names = [r[0] for r in conn.execute('SELECT name FROM encoders ORDER BY name')]
        if not names:
            raise ValueError('No encoders in Stage 1 catalog')
        options, values = [], []
        for name in names:
            output = run_ffmpeg(executable, '-hide_banner', '-h', f'encoder={name}')
            if not re.search(r'^Encoder\s+' + re.escape(name) + r'\s+\[', output, re.M):
                raise ValueError(f'Unexpected encoder help for {name}')
            try:
                opts, vals = parse_options(output)
            except ValueError as exc:
                raise ValueError(f'{name}: {exc}') from exc
            options.extend((name, *row) for row in opts)
            values.extend((name, *row) for row in vals)
        if not options or not values:
            raise ValueError('No options or named values parsed')
        with conn:
            conn.execute('BEGIN')
            conn.execute('''CREATE TABLE IF NOT EXISTS encoder_options (
                encoder TEXT NOT NULL REFERENCES encoders(name) ON DELETE CASCADE,
                section TEXT NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL,
                flags TEXT NOT NULL, default_value TEXT, minimum TEXT, maximum TEXT,
                description TEXT NOT NULL, PRIMARY KEY(encoder, section, name))''')
            conn.execute('''CREATE TABLE IF NOT EXISTS encoder_option_values (
                encoder TEXT NOT NULL, section TEXT NOT NULL, option_name TEXT NOT NULL,
                name TEXT NOT NULL, value TEXT, flags TEXT NOT NULL,
                description TEXT NOT NULL, PRIMARY KEY(encoder, section, option_name, name),
                FOREIGN KEY(encoder, section, option_name) REFERENCES encoder_options(encoder, section, name) ON DELETE CASCADE)''')
            conn.execute('DELETE FROM encoder_option_values')
            conn.execute('DELETE FROM encoder_options')
            conn.executemany('INSERT INTO encoder_options VALUES (?,?,?,?,?,?,?,?,?)', options)
            conn.executemany('INSERT INTO encoder_option_values VALUES (?,?,?,?,?,?,?)', values)
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Database validation failed')
        print(f'encoder_options: {len(options)}')
        print(f'encoder_option_values: {len(values)}')
        print(f'Stage 3 complete: {db}')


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
