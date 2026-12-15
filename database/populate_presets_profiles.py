#!/usr/bin/env python3
"""Stage 10: supplement missing preset/profile choices, with provenance."""
import argparse
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from ffmpeg_db_builder import DEFAULT_DB, run_ffmpeg

PRESETS = 'ultrafast superfast veryfast faster fast medium slow slower veryslow placebo'.split()
PROFILES = {
    'x264': 'baseline main high high10 high422 high444'.split(),
    'x265': ('main main10 mainstillpicture msp main-intra main10-intra main444-8 '
             'main444-intra main444-stillpicture main422-10 main422-10-intra '
             'main444-10 main444-10-intra main12 main12-intra main422-12 '
             'main422-12-intra main444-12 main444-12-intra').split(),
}
SECTION = 'Supplemental encoder AVOptions'
# Upstream x265 headers explicitly mark these profiles unsupported.
X265_UNSUPPORTED = {'main444-16-intra', 'main444-16-stillpicture'}


def candidates(family, option, include_dirs):
    symbol = f'{family}_{option}_names'
    for directory in include_dirs:
        path = directory / f'{family}.h'
        if not path.is_file():
            continue
        text = re.sub(r'/\*.*?\*/|//[^\n]*', '', path.read_text(), flags=re.S)
        match = re.search(r'\b' + symbol + r'\s*\[\s*\]\s*=\s*\{(.*?)\}', text, re.S)
        if match:
            names = list(dict.fromkeys(re.findall(r'"([\w-]+)"', match[1])))
            if family == 'x265' and option == 'profile':
                names = [name for name in names if name not in X265_UNSUPPORTED]
            if names:
                return names, f'header:{path}'
        print(f'WARNING: no usable {symbol} in {path}; trying fallback')
    return (PRESETS if option == 'preset' else PROFILES[family]), f'bundled:{symbol}'


def probe(executable, encoder, option, name, formats):
    # A real one-frame encode avoids guessing native structure sizes or ABI.
    for pix in formats:
        cmd = [executable, '-nostdin', '-hide_banner', '-loglevel', 'warning',
               '-f', 'lavfi', '-i', f'color=size=128x128:rate=25,format={pix}', '-frames:v', '1',
               '-an', '-filter_threads', '1', '-pix_fmt', '+' + pix, '-c:v', encoder,
               '-threads', '1', '-' + option + ':v', name]
        if encoder == 'libx265':
            cmd += ['-x265-params', 'pools=none:frame-threads=1:log-level=error']
        cmd += ['-f', 'null', '-']
        try:
            result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                    timeout=20, env={**os.environ, 'LC_ALL': 'C'})
        except subprocess.TimeoutExpired:
            print(f'WARNING: probe timed out: {encoder} {option}={name} ({pix})')
            continue
        if result.returncode == 0 and b'Incompatible pixel format' not in result.stderr:
            return pix
    return None


def formats_for(encoder, option, name):
    if encoder == 'libx264rgb':
        return ['bgr24']
    if option == 'preset':
        return ['yuv420p', 'yuv420p10le']
    if encoder == 'libx264':
        return {'high10': ['yuv420p10le'], 'high422': ['yuv422p', 'yuv422p10le'],
                'high444': ['yuv444p', 'yuv444p10le']}.get(name, ['yuv420p'])
    if encoder == 'libx265':
        chroma = '444' if '444' in name else '422' if '422' in name else '420'
        depth = '16' if '16' in name else '12' if '12' in name else '10' if '10' in name or chroma == '422' else ''
        return ['yuv' + chroma + 'p' + (depth + 'le' if depth else '')]
    return ['yuv420p', 'yuv422p']


def populate(db, executable=None, include_dirs=()):
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=rw', uri=True)) as conn:
        conn.execute('PRAGMA foreign_keys=ON')
        info = conn.execute('SELECT executable, build_output FROM ffmpeg_build_info WHERE id=1').fetchone()
        if not info:
            raise ValueError('Missing Stage 1 build information')
        executable = executable or info[0]
        if run_ffmpeg(executable, '-version') != info[1]:
            raise ValueError('FFmpeg build differs from Stage 1')
        encoders = {r[0] for r in conn.execute('SELECT name FROM encoders')}
        with conn:
            conn.execute('BEGIN')
            conn.execute('''CREATE TABLE IF NOT EXISTS encoder_option_provenance (
                encoder TEXT NOT NULL, section TEXT NOT NULL, option_name TEXT NOT NULL,
                name TEXT NOT NULL, source TEXT NOT NULL, validation TEXT NOT NULL,
                position INTEGER NOT NULL,
                PRIMARY KEY(encoder, section, option_name, name),
                FOREIGN KEY(encoder, section, option_name, name)
                REFERENCES encoder_option_values(encoder, section, option_name, name) ON DELETE CASCADE)''')
            conn.execute('''DELETE FROM encoder_option_values WHERE EXISTS (
                SELECT 1 FROM encoder_option_provenance p WHERE
                (p.encoder,p.section,p.option_name,p.name) =
                (encoder_option_values.encoder,encoder_option_values.section,
                 encoder_option_values.option_name,encoder_option_values.name))''')
            conn.execute('DELETE FROM encoder_options WHERE section=?', (SECTION,))
            jobs = [(e,o) for e in ('libx264','libx264rgb','libx265') for o in ('preset','profile')]
            jobs += [('libsvtav1','preset'), ('mpeg2video','profile'), ('vp9','profile')]
            for encoder, option in jobs:
                if encoder not in encoders:
                    continue
                parents = conn.execute('SELECT section,type,flags,minimum,maximum FROM encoder_options WHERE encoder=? AND name=?', (encoder,option)).fetchall()
                if len(parents) > 1:
                    raise ValueError(f'Ambiguous option: {encoder} {option}')
                if conn.execute('SELECT 1 FROM encoder_option_values WHERE encoder=? AND option_name=?', (encoder,option)).fetchone():
                    continue
                if not parents and encoder not in ('mpeg2video','vp9'):
                    print(f'WARNING: option not advertised: {encoder} {option}'); continue
                if parents:
                    section, kind, flags, lo, hi = parents[0]
                else:
                    section, kind, flags, lo, hi = SECTION, 'int', 'E..V.......', None, None
                if encoder == 'libsvtav1':
                    if kind != 'int' or not (lo and hi and re.fullmatch(r'-?\d+',lo) and re.fullmatch(r'-?\d+',hi)) or not 0 <= int(hi)-int(lo) <= 100:
                        print('WARNING: unexpected SVT preset range'); continue
                    names = [str(i) for i in range(int(lo),int(hi)+1)]
                    source = 'ffmpeg:reported numeric range'
                elif encoder in ('mpeg2video','vp9'):
                    names = ['simple','main','high'] if encoder == 'mpeg2video' else ['0','1','2','3']
                    source = 'bundled:codec profile candidates'
                else:
                    names, source = candidates('x265' if encoder == 'libx265' else 'x264',option,include_dirs)
                accepted = []
                for position, name in enumerate(names):
                    if encoder == 'libsvtav1':
                        validation = 'reported range; not encode-tested'
                    else:
                        pix = probe(executable,encoder,option,name,formats_for(encoder,option,name))
                        if pix is None:
                            print(f'Not confirmed: {encoder} {option}={name}'); continue
                        validation = f'one-frame encode (exact pixel format): {pix}'
                    accepted.append((position,name,validation))
                if not accepted:
                    print(f'WARNING: no confirmed choices: {encoder} {option}'); continue
                if not parents:
                    conn.execute('INSERT INTO encoder_options VALUES (?,?,?,?,?,?,?,?,?)', (encoder,section,option,kind,flags,None,None,None,'Supplemental codec profile choices'))
                for position,name,validation in accepted:
                    value = name if encoder in ('libsvtav1','vp9') else ({'simple':'5','main':'4','high':'1'}[name] if encoder == 'mpeg2video' else None)
                    conn.execute('INSERT INTO encoder_option_values VALUES (?,?,?,?,?,?,?)', (encoder,section,option,name,value,flags, 'Default (Automatic)' if encoder == 'libsvtav1' and name == '-2' else ''))
                    conn.execute('INSERT INTO encoder_option_provenance VALUES (?,?,?,?,?,?,?)', (encoder,section,option,name,source,validation,position))
                print(f'{encoder} {option}: {len(accepted)} ({source})')
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Database validation failed')
        print('encoder_option_provenance:', conn.execute('SELECT count(*) FROM encoder_option_provenance').fetchone()[0])
        print(f'Stage 10 complete: {db}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--ffmpeg')
    parser.add_argument('--include-dir', type=Path, action='append', default=[])
    args = parser.parse_args()
    try:
        populate(args.db,args.ffmpeg,args.include_dir + [Path('/usr/local/include'),Path('/usr/include')])
    except (OSError, sqlite3.Error, subprocess.SubprocessError, ValueError) as exc:
        print(f'ERROR: {exc}',file=sys.stderr); return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
