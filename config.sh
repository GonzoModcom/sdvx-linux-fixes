#!/usr/bin/env bash
# Open the spice2x settings (close the game first)
exec "$(cd "$(dirname "$0")" && pwd)/launch.sh" -cfg "$@"
