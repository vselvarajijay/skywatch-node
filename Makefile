# Needs Docker, make, uv, CMake, Ninja and a C++ compiler. The Swift SDK needs a Mac.
# The board's checks and the firmware build run in pinned images, so that results do not depend
# on your computer.

KICAD_IMAGE := kicad/kicad:9.0.9@sha256:e638b79b0321f29395a5b783e94bb9f3c73303e8da15da27b8f5cb4b67a37729
# The same KiCad version with 3D part models, used only to render images.
KICAD_3D_IMAGE := kicad/kicad:9.0.9-full@sha256:f7d67c2bfff3733b84d5ef9b47eff152a69c1cd7ac1f8060bcc1d98a857a8913
# KiBot 1.9.0 with the same KiCad version. It writes the files for the board maker.
KIBOT_IMAGE := ghcr.io/inti-cmnb/kicad9_auto@sha256:ec810b8ddc3c2faba5d5d79a1dbc7863410bd1ba7cf931b65e174c84e7cb82f2
IDF_IMAGE := espressif/idf:v5.5.7@sha256:aa17bee083eb2dddc80b9e42303da1b37c2339cec539fcb38ebf32c5c3e5cafe
ESPTOOL := uvx esptool@5.7.0

RUN = docker run --rm --user "$$(id -u):$$(id -g)" --env HOME=/tmp --volume "$(CURDIR):/work"
DOCKER = $(RUN) --platform linux/amd64 --env PYTHONDONTWRITEBYTECODE=1 \
	--env PYTHONFAULTHANDLER=1 \
	--env KICAD9_SYMBOL_DIR=/usr/share/kicad/symbols \
	--env KICAD9_FOOTPRINT_DIR=/usr/share/kicad/footprints --workdir /work
KICAD = $(DOCKER) $(KICAD_IMAGE) sh scripts/retry_crash.sh
KIBOT = $(DOCKER) $(KIBOT_IMAGE) kibot
KICAD_3D = $(DOCKER) $(KICAD_3D_IMAGE)
IDF = $(RUN) --env IDF_COMPONENT_MANAGER=0 --workdir /work/firmware/$(1) $(IDF_IMAGE) \
	idf.py -B /work/build/$(1) -D SDKCONFIG=/work/build/$(1)/sdkconfig build

.PHONY: help host simulator check case case-a1 check-case case-images rail-study rf-geometry check-python check-board check-checker simulate check-firmware check-python-sdk \
	check-react-native check-swift build-ios check-android firmware vectors export generate images \
	flash-main flash-drone clean

help: ## List the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/' | expand -t 20

check: check-python check-board check-checker check-case simulate check-firmware check-python-sdk check-react-native ## Run every check that works on any computer

# --- Hardware ---

include scripts/engineering.mk
include scripts/audit.mk

check-python: ## Lint the Python code, and check the design data
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest

rf-geometry: ## Inspect amplifier and antenna protection ground paths without changing the PCB
	$(KICAD) python3 scripts/amplifier_geometry.py
	uv run scripts/amplifier_returns.py

rail-study: ## Compare U40 copper alternatives, DRC, back references and DC feed drop
	$(KICAD) python3 scripts/rail_geometry.py
	uv run scripts/rail_copper.py

check-board: ## Check the KiCad files
	$(KICAD) python3 scripts/validate.py

check-checker: ## Check deliberate mistakes and the filled return paths
	$(KICAD) python3 -m unittest tests/kicad/test_checker.py tests/kicad/test_return_paths.py

simulate: ## Simulate the filters, supply, reset and USB-C circuits
	$(KICAD) python3 scripts/simulate.py

generate: ## Rewrite the KiCad files and the parts list from parts.json and layout.py
	$(KICAD) python3 scripts/generate.py

export: ## Write the order package for PCBWay to build/. It orders nothing
	rm -rf build/order
	mkdir -p build/order
	$(KIBOT) --board-file hardware/skywatch_receiver.kicad_pcb \
		--schematic hardware/skywatch_receiver.kicad_sch --plot-config hardware/kibot.yaml \
		--out-dir build/order --no-auto-download
	$(KICAD_3D) scripts/render_board.sh build/order/renders
	$(KICAD) python3 scripts/export.py

images: ## Render docs/images from the KiCad files
	$(KICAD_3D) scripts/images.sh

# The CAD library needs a newer Python than the rest of the project.
CAD = uv run --quiet --no-project --python 3.12 --with build123d==0.15.0 python scripts/case.py
BLENDER ?= /Applications/Blender.app/Contents/MacOS/Blender

case: ## Rewrite the printed case from scripts/case.py
	$(CAD) write

case-a1: ## Put both case parts on one plate for a Bambu Lab A1. Needs Bambu Studio
	uv run python scripts/case_plate.py

check-case: ## Check CAD fit and report saved STEP discrepancies
	$(CAD) check

case-images: ## Render current CAD without writing print files. Set BLENDER to its path
	$(CAD) preview
	$(KICAD_3D) kicad-cli pcb export glb --force --subst-models --no-dnp --include-tracks \
		--include-pads --include-silkscreen --include-soldermask \
		--output build/case/board.glb hardware/skywatch_receiver.kicad_pcb
	$(BLENDER) --background --factory-startup --python-exit-code 1 --python scripts/case_render.py

# --- Firmware ---

build/host/build.ninja:
	cmake -S firmware/host -B build/host -G Ninja -DSANITIZE=$(or $(SANITIZE),OFF)

host: build/host/build.ninja # The tests and the simulated receiver, for this computer
	cmake --build build/host

check-firmware: host ## Test the firmware's shared code on this computer
	ctest --test-dir build/host --output-on-failure --timeout 120

vectors: host ## Rewrite the sample messages that all SDKs are tested with
	build/host/vectors > sdk/test-vectors.json

simulator: host ## Run a simulated receiver on port 7373
	build/host/skywatch-sim

firmware: firmware-main firmware-drone ## Build both programs

firmware-%:
	mkdir -p build/$*
	$(call IDF,$*)

flash-main: ## Flash the main chip. PORT is the receiver's USB port
	cd build/main && $(ESPTOOL) --chip esp32s3 --port $(PORT) write-flash @flash_args

flash-drone: ## Flash the drone chip, through the main chip
	uv run --project sdk/python skywatch --port $(PORT) program-drone-chip
	cd build/drone && $(ESPTOOL) --chip esp32c5 --port $(PORT) --before no-reset --after no-reset \
		write-flash @flash_args

# --- SDKs ---

check-python-sdk: host ## Test the Python SDK, also against the simulated receiver
	cd sdk/python && SKYWATCH_SIM=$(CURDIR)/build/host/skywatch-sim uv run pytest

check-react-native: ## Test the React Native SDK
	cd sdk/react-native && npm ci --ignore-scripts && npm run check && npm test && npm run build

check-swift: ## Test the Swift SDK. Needs a Mac
	swift test --package-path sdk/swift --scratch-path build/swift

build-ios: ## Compile the Swift SDK for iPhones. Needs a Mac with Xcode
	cd sdk/swift && xcodebuild -quiet -scheme SkywatchKit -destination generic/platform=iOS \
		-derivedDataPath ../../build/ios build

check-android: ## Test the Android SDK. Needs the Android SDK
	cd sdk/android && ./gradlew testDebugUnitTest assembleRelease

clean: ## Delete build/
	rm -rf build
