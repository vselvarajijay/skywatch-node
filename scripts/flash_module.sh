#!/bin/sh
# Flash a Jetson Orin Nano module for the airspace carrier, in one command.
#
#     scripts/flash_module.sh /path/to/Linux_for_Tegra
#
# Run it on an x86 Ubuntu computer with NVIDIA's Jetson Linux files already unpacked. Put the
# module in recovery mode and connect its USB-C port first. IT ERASES THE MODULE AND ITS SSD.
#
# NVIDIA's instructions for a carrier without an ID EEPROM say to set cvb_eeprom_read_size to 0.
# This script does that and then runs NVIDIA's flash command. Not yet run on a real module.
set -eu

l4t=${1:?usage: flash_module.sh /path/to/Linux_for_Tegra}
cd "$l4t"
[ -x ./l4t_initrd_flash.sh ] || { echo "no l4t_initrd_flash.sh in $l4t" >&2; exit 1; }

set -- $(grep -l cvb_eeprom_read_size bootloader/generic/BCT/*misc*p3767*.dts)
[ $# -eq 1 ] || { echo "expected one boot settings file, found $#: $*" >&2; exit 1; }
settings=$1

count=$(lsusb -d 0955: | wc -l)
[ "$count" -eq 1 ] || { echo "found $count NVIDIA devices in recovery mode, expected 1" >&2; exit 1; }

printf 'This erases the module and its SSD. Type ERASE to go on: '
read -r answer
[ "$answer" = ERASE ] || exit 1

[ -f "$settings.original" ] || sudo cp "$settings" "$settings.original"
sudo sed -i 's/\(cvb_eeprom_read_size *= *\)<0x[0-9a-fA-F]*>/\1<0x0>/' "$settings"
grep -q 'cvb_eeprom_read_size *= *<0x0>' "$settings" || { echo "could not change $settings" >&2; exit 1; }

sudo ./l4t_initrd_flash.sh --erase-all jetson-orin-nano-devkit-super internal
