#!/usr/bin/python3
# FreeFactory - Factory variable substitution
# Copyright 2026 James Hines and Karl Swisher
# Licensed under GPLv3 or later.

"""Resolve Factory variables without modifying the original Factory data."""

import re
import os
from pathlib import Path
from datetime import datetime
from fractions import Fraction


VARIABLE_FIELDS = (
    "MANUALOPTIONSINPUT",
    "MANUALOPTIONSOUTPUT",
    "VIDEOFILTERS",
    "AUDIOFILTERS",
)

SUPPORTED_VARIABLES = (
    "FACTORYNAME", "ENCODELENGTH", "DURATION", "VIDEOWIDTH",
    "VIDEOHEIGHT", "VIDEOSIZE", "VIDEOFRAMERATE", "TOTALFRAMES",
    "AUDIOCHANNELS", "AUDIOSAMPLERATE", "OUTPUTDIRECTORY", "DATE", "TIME",
    "STEM", "OUTDIR",
)

# Consume native FFmpeg expansions before matching FreeFactory tokens.
# Also leave backslash-escaped braces and existing lowercase tokens alone.
_TOKEN = re.compile(r"%\{[^{}]*\}|\\\{|\{([A-Z][A-Z0-9_]*)\}")


class FactoryVariableError(ValueError):
    """A requested Factory variable is missing or invalid."""


def _duration(value):
    """Parse seconds or HH:MM:SS[.fraction] into exact rational seconds."""
    if re.fullmatch(r"\d+(?:\.\d+)?", value):
        return Fraction(value)
    match = re.fullmatch(r"(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)", value)
    if match:
        h, m, s = match.groups()
        return int(h) * 3600 + int(m) * 60 + Fraction(s)
    raise ValueError("expected seconds or HH:MM:SS[.fraction]")


def _decimal(value):
    """Format a finite decimal fraction without floating-point rounding."""
    whole, remainder = divmod(value.numerator, value.denominator)
    digits = []
    while remainder:
        digit, remainder = divmod(remainder * 10, value.denominator)
        digits.append(str(digit))
    return str(whole) + ("." + "".join(digits) if digits else "")


def substitute_factory_variables(
    factory_data, *, factory_name=None, input_path=None, now=None
):
    """Return a shallow copy with recognized variables resolved in text fields.

    Values are resolved lazily: unused variables need not be configured.
    factory_name is supplied by the caller; now defaults to local time.
    TOTALFRAMES rounds duration * configured frame rate upward (nominal count).
    Unknown tokens are preserved for compatibility with existing Factories.
    """
    result = dict(factory_data)
    now = datetime.now() if now is None else now
    cache = {}

    def required(key):
        value = factory_data.get(key)
        if value is None or not str(value).strip():
            raise ValueError(f"{key} is not configured")
        return str(value).strip()

    def resolve(name):
        if name in cache:
            return cache[name]
        if name == "FACTORYNAME":
            if factory_name is None or not str(factory_name).strip():
                raise ValueError("Factory name was not supplied")
            value = str(factory_name)

        elif name == "STEM":
            if str(factory_data.get("FACTORYTYPE", "")).strip().lower() == "internal":
                value = str(factory_name or "output")
            elif input_path is not None and str(input_path).strip():
                value = Path(input_path).stem
            else:
                raise ValueError("Input filename was not supplied")

        elif name == "OUTDIR":
            value = str(Path(factory_data.get("OUTPUTDIRECTORY") or "."))
            if not value.endswith(os.sep):
                value += os.sep

        elif name == "DATE":
            value = now.strftime("%Y-%m-%d")
        elif name == "TIME":
            value = now.strftime("%H:%M:%S")
        elif name == "DURATION":
            value = _decimal(_duration(required("ENCODELENGTH")))
        elif name in ("VIDEOWIDTH", "VIDEOHEIGHT"):
            size = required("VIDEOSIZE")
            match = re.fullmatch(r"([1-9]\d*)[xX]([1-9]\d*)", size)
            if not match:
                raise ValueError("VIDEOSIZE must be WIDTHxHEIGHT")
            value = match.group(1 if name == "VIDEOWIDTH" else 2)
        elif name == "TOTALFRAMES":
            duration = _duration(required("ENCODELENGTH"))
            rate = Fraction(required("VIDEOFRAMERATE"))
            if rate <= 0:
                raise ValueError("VIDEOFRAMERATE must be positive")
            frames = duration * rate
            value = str(-(-frames.numerator // frames.denominator))
        else:
            value = required(name)
        cache[name] = value
        return value

    for field in VARIABLE_FIELDS:
        original = factory_data.get(field)
        if not isinstance(original, str):
            continue

        def replace(match):
            name = match.group(1)
            if name not in SUPPORTED_VARIABLES:
                return match.group(0)
            try:
                return resolve(name)
            except (ValueError, ZeroDivisionError) as exc:
                raise FactoryVariableError(
                    f"{field}: cannot resolve {{{name}}}: {exc}"
                ) from exc

        result[field] = _TOKEN.sub(replace, original)
    return result
