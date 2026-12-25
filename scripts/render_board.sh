#!/bin/sh
# Render both sides of the board into a folder. Needs the KiCad image with the 3D part models.
set -eu

mkdir -p "$1"
for side in top bottom; do
    kicad-cli pcb render --side "$side" --width 1200 --height 1500 --zoom 0.84 \
        --background transparent --quality basic --output "$1/board-$side.png" \
        hardware/skywatch_receiver.kicad_pcb
done
