#!/usr/bin/env bash
set -euo pipefail

# Create the FreeFactory system group if necessary.
if ! getent group freefactory >/dev/null; then
    sudo groupadd --system freefactory
fi

# Add the current user to the FreeFactory group.
sudo usermod -aG freefactory "$(id -un)"

# Create shared database and log directories.
sudo install -d -o root -g freefactory -m 2775 \
    /var/lib/freefactory \
    /var/lib/freefactory/logs

# Check for FFmpeg.
if ffmpeg_path=$(command -v ffmpeg); then
    echo "FFmpeg detected: $ffmpeg_path"
else
    echo "WARNING: FFmpeg was not found in PATH."
fi

echo
echo "FreeFactory setup complete."
echo "Log out and back in, or run:"
echo "    newgrp freefactory"
echo
echo "Launch FreeFactoryQt to initialize the database."
