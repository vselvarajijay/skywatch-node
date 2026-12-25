#!/bin/sh
# Render one board's docs/images from its KiCad files. Run it with `make images`.
# Needs the KiCad image that includes the 3D part models.
set -eu

case "${BOARD:-rev-b}" in
    rev-b) folder=sensor-board prefix="" height=600 zoom=2.2 ;;
    rev-c) folder=sensor-board-rev-c prefix=rev-c- height=1400 zoom=1 ;;
    radio) folder=radio-board prefix=radio- height=1240 zoom=1.25 project=radio_board ;;
    pocket) folder=pocket prefix=pocket- width=1200 height=1500 zoom=0.94 project=pocket_board ;;
    *) echo "unknown board $BOARD" >&2; exit 1 ;;
esac
board=hardware/$folder/${project:-pi_sensor_board}.kicad_pcb
schematic=hardware/$folder/${project:-pi_sensor_board}.kicad_sch
images=docs/images
mkdir -p "$images"

for side in top bottom; do
    kicad-cli pcb render --side "$side" --width "${width:-1600}" --height "$height" --zoom "$zoom" \
        --background transparent --quality basic \
        --output "$images/${prefix}board-$side.png" "$board"
done

work=$(mktemp -d)
kicad-cli sch export svg --output "$work" "$schematic"
mv "$work"/*.svg "$images/${prefix}schematic.svg"
kicad-cli sch export pdf --output "$images/${prefix}schematic.pdf" "$schematic"
