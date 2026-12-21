"""Read encoder choices from the FreeFactory FFmpeg database."""
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

DATABASE = Path('/var/lib/freefactory/ffmpeg_options.db')


def get_encoder_choices(encoder, option, db_path=None):
    path = Path(db_path) if db_path is not None else DATABASE
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            parents = db.execute('SELECT section, default_value FROM encoder_options WHERE encoder=? AND name=?', (encoder, option)).fetchall()
            if len(parents) != 1:
                return [], None, {}
            section, default = parents[0]
            rows = db.execute('''SELECT v.name, v.value, v.description
                FROM encoder_option_values v LEFT JOIN encoder_option_provenance p
                ON (v.encoder,v.section,v.option_name,v.name) = (p.encoder,p.section,p.option_name,p.name)
                WHERE v.encoder=? AND v.section=? AND v.option_name=?
                ORDER BY COALESCE(p.position, v.rowid), v.name''', (encoder, section, option)).fetchall()
    except sqlite3.Error as exc:
        logging.getLogger(__name__).warning('Cannot read FFmpeg database: %s', exc)
        return [], None, {}
    values = [r[0] for r in rows]
    if default is not None:
        default = default.strip().strip('"').strip("'")
        if default not in values:
            default = next((name for name, value, _ in rows if value == default), None)
    labels = {name: description for name, _, description in rows if description == 'Default (Automatic)'}
    return values, default, labels


def get_flag_choices(category, *, encoder=None, muxer=None, db_path=None):
    """Return {flag: description}; optionally restrict private flags to a codec/muxer.

    Database errors propagate so an unavailable database is not mistaken for
    an empty list of supported flags.
    """
    category = category.lower()
    path = Path(db_path) if db_path is not None else DATABASE
    if category in ('flags', 'flags2', 'fflags'):
        sql = 'SELECT name, description FROM global_option_values WHERE option_name=?'
        args = [category]
    elif category == 'movflags':
        sql = 'SELECT name, description FROM muxer_option_values WHERE option_name=?'
        args = [category]
        if muxer:
            sql += ' AND muxer=?'
            args.append(muxer)
    elif category in ('mpvflags', 'mpv_flags'):
        sql = 'SELECT name, description FROM encoder_option_values WHERE option_name=?'
        args = ['mpv_flags']
        if encoder:
            sql += ' AND encoder=?'
            args.append(encoder)
    else:
        raise ValueError(f'Unknown flag category: {category}')
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute(sql + ' ORDER BY name, description', args).fetchall()
    descriptions = {}
    for name, description in rows:
        parts = descriptions.setdefault(name, [])
        if description and description not in parts:
            parts.append(description)
    return {name: ' / '.join(parts) for name, parts in descriptions.items()}


def get_compatible_muxers(*encoders, db_path=None):
    """Return {muxer: tuple of extensions} excluding known incompatibilities.

    Blank, copy and unresolved codecs impose no restriction. Unknown
    compatibility is retained. Database errors propagate to the caller.
    """
    path = Path(db_path) if db_path is not None else DATABASE
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        codecs = set()
        for encoder in encoders:
            name = (encoder or '').strip()
            if not name or name.lower() == 'copy':
                continue
            row = db.execute('SELECT COALESCE(NULLIF(codec, \'\'), name) FROM encoders WHERE name=?', (name,)).fetchone()
            codec = row[0] if row else name
            if db.execute('SELECT 1 FROM codecs WHERE name=?', (codec,)).fetchone():
                codecs.add(codec)
        sql = '''SELECT m.name, i.extensions FROM muxers m
                 LEFT JOIN muxers_info i ON i.muxer=m.name'''
        args = sorted(codecs)
        if args:
            placeholders = ','.join('?' for _ in args)
            sql += f''' WHERE NOT EXISTS (
                SELECT 1 FROM muxer_compatibility c
                WHERE c.muxer=m.name AND c.compatible=0
                AND c.codec IN ({placeholders}))'''
        rows = db.execute(sql + ' ORDER BY m.name', args).fetchall()
    return {name: tuple(sorted({'.' + ext.strip().lower().lstrip('.')
                               for ext in (extensions or '').split(',')
                               if ext.strip()}))
            for name, extensions in rows}


def get_compatible_extensions(*encoders, db_path=None):
    """Return sorted, unique dotted extensions of candidate muxers."""
    muxers = get_compatible_muxers(*encoders, db_path=db_path)
    return sorted({ext for extensions in muxers.values() for ext in extensions})


def get_filter_choices(media, *, db_path=None):
    """Return {filter: description} for simple one-input/one-output filters.

    As with get_flag_choices(), database errors propagate to the caller.
    Complex, source, sink and cross-media filters are deliberately excluded.
    """
    signatures = {'audio': 'A', 'video': 'V'}
    try:
        signature = signatures[media.lower()]
    except KeyError:
        raise ValueError(f'Unknown filter media type: {media}') from None
    path = Path(db_path) if db_path is not None else DATABASE
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('''SELECT name, description FROM filters
            WHERE inputs=? AND outputs=?
            ORDER BY name''', (signature, signature)).fetchall()
    return dict(rows)
