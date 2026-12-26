#!/usr/bin/env bash
# From repository root after make rf-geometry six-layer. No board writes or external exports.
set -euo pipefail
mkdir -p build/em-trial
out=$(mktemp -d "$PWD/build/em-trial/run-XXXXXXXX")
echo "Solver inputs and results in $out"
pcb=hardware/skywatch_receiver.kicad_pcb
uv run scripts/field_trial_geometry.py control "$pcb" build/electronics/amplifiers.json \
  --out "$out" | tee "$out/inputs.log"
uv run scripts/field_trial_geometry.py trial "build/six-layer/$pcb" build/six-layer/amplifiers.json \
  --out "$out" | tee -a "$out/inputs.log"
cp scripts/field_trial*.m "$out"
cd "$out"
# Pins from thliebig/openEMS-Project v0.37.0. Verify every archive before building.
fetch() {
  curl -fsSL --retry 3 "https://codeload.github.com/thliebig/$1/tar.gz/$2" -o "$1.tgz"
  echo "$3  $1.tgz" | shasum -a 256 --check
}
fetch fparser 4b9c845b449b520c4b8c5f23c74cd04820084f81 \
  07f320b67df0f80a13766b0a74b2372edcba465ee33366bc57962bdfb76c0d1b
fetch CSXCAD c46e3206f20027b0b4605c797d07bddab76de942 \
  d1a2e032c3611a227252b860d727b926ebd8b311b505248f9f5c000aa8fced4c
fetch openEMS 305df56aa7df4d2f18c687083f484a96f9a22610 \
  34cfc4132e97c311ad52401757db49f7f24a7c9b66b202e70dfd565843527455

docker run --rm -i --volume "$out:/calc" --workdir /calc \
  -e "RUN_UID=$(id -u)" -e "RUN_GID=$(id -g)" -e DEBIAN_FRONTEND=noninteractive \
  debian@sha256:db311a288aef4e4e0a3c2c1de9a948150774c7a16ac449fc117c899faff8902c \
  bash -se <<'DOCKER' | tee solver.log
apt-get update -qq
apt-get install --no-install-recommends -y cmake ninja-build build-essential \
  libboost-program-options-dev libboost-thread-dev libboost-system-dev libboost-filesystem-dev \
  libboost-date-time-dev libboost-serialization-dev libboost-chrono-dev libboost-regex-dev \
  libboost-iostreams-dev libhdf5-dev libvtk9-dev libtinyxml-dev libzmq3-dev libfftw3-dev \
  octave ca-certificates libcgal-dev util-linux
for name in fparser CSXCAD openEMS; do
  mkdir "/tmp/$name"
  tar xzf "$name.tgz" --strip-components=1 -C "/tmp/$name"
  cmake -S "/tmp/$name" -B "/tmp/build-$name" -GNinja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/opt/openems -DFPARSER_ROOT_DIR=/opt/openems -DCSXCAD_ROOT_DIR=/opt/openems
  cmake --build "/tmp/build-$name" --parallel 6 --target install
done
HOME=/tmp setpriv --reuid "$RUN_UID" --regid "$RUN_GID" --clear-groups \
  octave -q --no-gui --eval 'field_trial_review'
DOCKER
