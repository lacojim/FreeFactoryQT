"""Database-backed preset choices; preserves the original GUI interface."""
from ffmpeg_db import get_encoder_choices


def get_presets_for(encoder: str):
    return get_encoder_choices(encoder, 'preset')
