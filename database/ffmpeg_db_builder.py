#!/usr/bin/env python3
"""Stage 1: build a fresh FFmpeg capability catalog. Never overwrite a database."""
import argparse
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timezone

DEFAULT_DB = Path('/opt/FreeFactory/database/ffmpeg_options.db')
MEDIA = {'V':'video', 'A':'audio', 'S':'subtitle', 'D':'data', 'T':'attachment'}

SCHEMA = '''
CREATE TABLE codecs (name TEXT PRIMARY KEY, type TEXT NOT NULL, encoder INTEGER NOT NULL, decoder INTEGER NOT NULL, flags TEXT NOT NULL, description TEXT NOT NULL);
CREATE TABLE encoders (name TEXT PRIMARY KEY, type TEXT NOT NULL, codec TEXT REFERENCES codecs(name), flags TEXT NOT NULL, description TEXT NOT NULL);
CREATE TABLE filters (name TEXT PRIMARY KEY, type TEXT NOT NULL, flags TEXT NOT NULL, inputs TEXT NOT NULL, outputs TEXT NOT NULL, description TEXT NOT NULL);
CREATE TABLE muxers (name TEXT PRIMARY KEY, flags TEXT NOT NULL, description TEXT NOT NULL);
CREATE TABLE bitstream_filters (name TEXT PRIMARY KEY, description TEXT);
CREATE TABLE pixel_formats (name TEXT PRIMARY KEY, nb_components INTEGER NOT NULL, bits_per_pixel INTEGER NOT NULL, flags TEXT NOT NULL, bit_depths TEXT NOT NULL);
CREATE TABLE ffmpeg_build_info (id INTEGER PRIMARY KEY CHECK(id=1), executable TEXT NOT NULL, version TEXT NOT NULL, build_output TEXT NOT NULL, built_at TEXT NOT NULL);
'''

def run_ffmpeg(executable, *args):
    return subprocess.run([executable, *args], check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True,
                          env={**os.environ, 'LC_ALL':'C'}).stdout

def matches(output, pattern):
    for line in output.splitlines():
        match = re.fullmatch(pattern, line.strip())
        if match:
            yield match.groups()

def parse_codecs(output):
    return [(name, MEDIA.get(flags[2], 'other'), int(flags[1]=='E'), int(flags[0]=='D'), flags, desc)
            for flags,name,desc in matches(output, r'([D.][E.][VASDT.][A-Z.]{3})\s+([\w-]+)\s+(.+)')]

def parse_encoders(output, codecs):
    rows = []
    for flags,name,desc in matches(output, r'([VAS][A-Z.]{5})\s+([\w-]+)\s+(.+)'):
        match = re.search(r'\(codec ([\w-]+)\)\s*$', desc)
        codec = match.group(1) if match else name
        rows.append((name, MEDIA[flags[0]], codec if codec in codecs else None, flags, desc))
    return rows

def parse_filters(output):
    rows = []
    for flags,name,inputs,outputs,desc in matches(output, r'([T.][S.][C.]?)\s+([\w-]+)\s+([AVN|]+)->([AVN|]+)\s+(.+)'):
        signature = inputs + outputs
        kind = 'mixed' if 'A' in signature and 'V' in signature else 'audio' if 'A' in signature else 'video' if 'V' in signature else 'dynamic' if 'N' in signature else 'other'
        rows.append((name,kind,flags,inputs,outputs,desc))
    return rows

def parse_muxers(output):
    return [(name,flags,desc) for flags,name,desc in matches(output, r'(D?E(?:d)?)\s+([\w,.-]+)\s+(.+)')]

def parse_bsfs(output):
    return [(line.strip(),None) for line in output.splitlines() if re.fullmatch(r'[\w-]+',line.strip())]

def parse_pix_fmts(output):
    return [(name,int(components),int(bpp),flags,depths) for flags,name,components,bpp,depths in matches(output,r'([I.][O.][H.][P.][B.])\s+([\w-]+)\s+(\d+)\s+(\d+)\s+([\d-]+)')]

def build(db, executable):
    version = run_ffmpeg(executable, '-version')
    if not version.startswith('ffmpeg version '):
        raise ValueError('Unexpected FFmpeg version output')
    def query(option):
        return run_ffmpeg(executable, '-hide_banner', option)
    codecs = parse_codecs(query('-codecs'))
    tables = {
        'codecs': codecs,
        'encoders': parse_encoders(query('-encoders'), {row[0] for row in codecs}),
        'filters': parse_filters(query('-filters')),
        'muxers': parse_muxers(query('-muxers')),
        'bitstream_filters': parse_bsfs(query('-bsfs')),
        'pixel_formats': parse_pix_fmts(query('-pix_fmts')),
        'ffmpeg_build_info': [(1, executable, version.splitlines()[0], version, datetime.now(timezone.utc).isoformat())],
    }
    for name, rows in tables.items():
        if not rows:
            raise ValueError(f'No rows parsed for {name}')
    # Exclusive creation prevents accidental destruction of an existing catalog.
    db.touch(exist_ok=False)
    try:
        conn = sqlite3.connect(db)
        try:
            conn.execute('PRAGMA foreign_keys=ON')
            conn.executescript(SCHEMA)
            with conn:
                for name, rows in tables.items():
                    placeholders = ','.join('?' for _ in rows[0])
                    conn.executemany(f'INSERT INTO {name} VALUES ({placeholders})', rows)
                if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                    raise ValueError('SQLite integrity check failed')
                if conn.execute('PRAGMA foreign_key_check').fetchall():
                    raise ValueError('Foreign key check failed')
        finally:
            conn.close()
    except BaseException:
        db.unlink(missing_ok=True)
        raise
    for name, rows in tables.items():
        print(f'{name}: {len(rows)}')
    print(f'Stage 1 complete: {db}')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--mode', choices=['rebuild'], default='rebuild', help='Accepted for the existing rebuild driver')
    args = parser.parse_args()
    try:
        build(args.db, args.ffmpeg)
    except (OSError, subprocess.SubprocessError, sqlite3.Error, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
