#!/bin/sh
# Build the firmware. Needs PICO_SDK_PATH and the ARM compiler: see the Dockerfile.
set -e
cd "$(dirname "$0")"
mkdir -p ../../build
out=${1:-../../build/radio-firmware}
cmake --fresh -G Ninja -S . -B "$out" -DPICO_BOARD=skywatch_radio -DCMAKE_BUILD_TYPE=Release > "$out.log" 2>&1 || { cat "$out.log"; exit 1; }
cmake --build "$out"
arm-none-eabi-size "$out/radio_board.elf"
