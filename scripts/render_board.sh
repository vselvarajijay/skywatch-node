#!/bin/sh
# The order package uses the original board. Only the docs request a larger preview.
set -eu

output=$1
if [ "$#" -eq 2 ]; then
    board=$2
    set -- --width 2880 --height 3600 --zoom 0.8 --quality high
else
    board=hardware/skywatch_receiver.kicad_pcb
    set -- --width 1200 --height 1500 --zoom 0.84 --quality basic
fi
mkdir -p "$output"
for side in top bottom; do
    kicad-cli pcb render --side "$side" "$@" --background transparent \
        --output "$output/board-$side.png" "$board"
done
