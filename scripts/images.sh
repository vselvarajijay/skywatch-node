#!/bin/sh
# Render docs/images from the KiCad files. Run it with `make images`.
# Needs the KiCad image that includes the 3D part models.
set -eu

schematic=hardware/skywatch_receiver.kicad_sch
images=docs/images

python3 scripts/copper.py "$images"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
kicad-cli sch export svg --output "$work" "$schematic"
mv "$work"/*.svg "$images/schematic.svg"
kicad-cli sch export pdf --output "$images/schematic.pdf" "$schematic"
