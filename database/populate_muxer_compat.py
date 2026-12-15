#!/usr/bin/env python3
"""Stage 9: query muxer/codec compatibility using FFmpeg's shared libraries."""
import argparse
import ctypes as C
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from contextlib import closing
from ffmpeg_db_builder import DEFAULT_DB, run_ffmpeg


class AVCodecDescriptor(C.Structure):
    _fields_ = [('id', C.c_int)]


def load_libraries(executable, build_output):
    path = shutil.which(executable)
    if not path:
        raise ValueError(f'FFmpeg executable not found: {executable}')
    output = subprocess.run(['ldd', os.path.realpath(path)], check=True,
                            capture_output=True, text=True,
                            env={**os.environ, 'LC_ALL': 'C'}).stdout
    libraries = {}
    for name in ('avformat', 'avcodec'):
        match = re.search(r'^\s*lib' + name + r'\.so\.\d+\s+=>\s+(/\S+)', output, re.M)
        if not match:
            raise ValueError(f'Cannot locate linked lib{name}; shared FFmpeg libraries required')
        lib = C.CDLL(match.group(1))
        version = getattr(lib, name + '_version')
        version.argtypes = []
        version.restype = C.c_uint
        v = version()
        expected = re.search(r'^lib' + name + r'\s+\d+\.\s*\d+\.\s*\d+\s*/\s*(\d+)\.\s*(\d+)\.\s*(\d+)', build_output, re.M)
        if not expected or (v >> 16, (v >> 8) & 255, v & 255) != tuple(map(int, expected.groups())):
            raise ValueError(f'lib{name} version differs from FFmpeg runtime')
        libraries[name] = lib
        print(f'lib{name}: {match.group(1)}')
    fmt, codec = libraries['avformat'], libraries['avcodec']
    fmt.av_guess_format.argtypes = [C.c_char_p, C.c_char_p, C.c_char_p]
    fmt.av_guess_format.restype = C.c_void_p
    codec.avcodec_descriptor_get_by_name.argtypes = [C.c_char_p]
    codec.avcodec_descriptor_get_by_name.restype = C.POINTER(AVCodecDescriptor)
    fmt.avformat_query_codec.argtypes = [C.c_void_p, C.c_int, C.c_int]
    fmt.avformat_query_codec.restype = C.c_int
    return fmt, codec


def populate(db, executable=None):
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=rw', uri=True)) as conn:
        conn.execute('PRAGMA foreign_keys=ON')
        info = conn.execute('SELECT executable, build_output FROM ffmpeg_build_info WHERE id=1').fetchone()
        if not info:
            raise ValueError('Missing Stage 1 build information')
        executable = executable or info[0]
        if run_ffmpeg(executable, '-version') != info[1]:
            raise ValueError('FFmpeg build differs from Stage 1; rebuild Stage 1 first')
        fmt, codec = load_libraries(executable, info[1])
        muxers = [r[0] for r in conn.execute('SELECT name FROM muxers ORDER BY name')]
        codecs = [r[0] for r in conn.execute('SELECT name FROM codecs ORDER BY name')]
        if not muxers or not codecs:
            raise ValueError('Empty Stage 1 catalog')
        ids = {}
        for name in codecs:
            desc = codec.avcodec_descriptor_get_by_name(name.encode())
            ids[name] = desc.contents.id if desc else None
        missing = [name for name, ident in ids.items() if ident is None]
        if missing:
            print('No codec descriptor (unknown): ' + ', '.join(missing))
        rows = []
        for muxer in muxers:
            ptr = fmt.av_guess_format(muxer.split(',')[0].encode(), None, None)
            if not ptr:
                print(f'Muxer not exposed by libavformat (unknown): {muxer}')
            for name, ident in ids.items():
                # FF_COMPLIANCE_NORMAL = 0. NULL means no API query was possible.
                result = fmt.avformat_query_codec(ptr, ident, 0) if ptr and ident is not None else None
                state = -1 if result is None or result < 0 else int(result > 0)
                rows.append((muxer, name, state, result))
        with conn:
            conn.execute('BEGIN')
            conn.execute('''CREATE TABLE IF NOT EXISTS muxer_compatibility (
                muxer TEXT NOT NULL REFERENCES muxers(name) ON DELETE CASCADE,
                codec TEXT NOT NULL REFERENCES codecs(name) ON DELETE CASCADE,
                compatible INTEGER NOT NULL CHECK(compatible IN (-1,0,1)),
                return_code INTEGER,
                PRIMARY KEY(muxer, codec))''')
            conn.execute('DELETE FROM muxer_compatibility')
            conn.executemany('INSERT INTO muxer_compatibility VALUES (?,?,?,?)', rows)
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Database validation failed')
        print(f'muxer_compatibility: {len(rows)}')
        for state, label in ((1, 'Supported'), (0, 'Unsupported'), (-1, 'Unknown')):
            count = conn.execute('SELECT count(*) FROM muxer_compatibility WHERE compatible=?', (state,)).fetchone()[0]
            print(f'{label}: {count}')
        print(f'Stage 9 complete: {db}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--ffmpeg', default=None)
    args = parser.parse_args()
    try:
        populate(args.db, args.ffmpeg)
    except (OSError, sqlite3.Error, subprocess.SubprocessError, ValueError, AttributeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
