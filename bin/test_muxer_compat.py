#!/usr/bin/env python3

import ctypes as C

# Explicitly use your FFmpeg 9.1 libraries.
avformat = C.CDLL("/usr/local/lib64/libavformat.so.63")
avcodec = C.CDLL("/usr/local/lib64/libavcodec.so.63")


class AVCodecDescriptor(C.Structure):
    _fields_ = [
        ("id", C.c_int),
    ]


avformat.av_guess_format.argtypes = [
    C.c_char_p, C.c_char_p, C.c_char_p
]
avformat.av_guess_format.restype = C.c_void_p

avcodec.avcodec_descriptor_get_by_name.argtypes = [
    C.c_char_p
]
avcodec.avcodec_descriptor_get_by_name.restype = (
    C.POINTER(AVCodecDescriptor)
)

avformat.avformat_query_codec.argtypes = [
    C.c_void_p, C.c_int, C.c_int
]
avformat.avformat_query_codec.restype = C.c_int

muxers = ["mp4", "mov", "matroska", "mxf", "webm", "mpegts"]

codecs = [
    "h264", "hevc", "mpeg2video", "prores",
    "dnxhd", "dvvideo", "vp9", "av1",
    "aac", "ac3", "pcm_s16le", "opus", "flac"
]

for muxer in muxers:
    fmt = avformat.av_guess_format(
        muxer.encode(), None, None
    )

    if not fmt:
        print(f"Unknown muxer: {muxer}")
        continue

    print(f"\n=== {muxer.upper()} ===")

    for codec in codecs:
        desc = avcodec.avcodec_descriptor_get_by_name(
            codec.encode()
        )

        if not desc:
            print(f"{codec:16} Codec not found")
            continue

        result = avformat.avformat_query_codec(
            fmt, desc.contents.id, 0
        )

        if result == 1:
            status = "SUPPORTED"
        elif result == 0:
            status = "NOT SUPPORTED"
        elif result < 0:
            status = "UNKNOWN"
        else:
            status = "SPECIAL CASE"

        print(f"{codec:16} {status:16} ({result})")
