"""Database-backed profile choices; preserves the original GUI interface."""
from ffmpeg_db import get_encoder_choices


def get_profiles_for(encoder: str):
    return get_encoder_choices(encoder, 'profile')
