# Everything runs in the pinned KiCad image, so results do not depend on your machine.
# Needs Docker, uv and make.

KICAD_IMAGE := kicad/kicad:9.0.9@sha256:e638b79b0321f29395a5b783e94bb9f3c73303e8da15da27b8f5cb4b67a37729
# The same KiCad version with 3D part models, used only to render images.
KICAD_3D_IMAGE := kicad/kicad:9.0.9-full@sha256:f7d67c2bfff3733b84d5ef9b47eff152a69c1cd7ac1f8060bcc1d98a857a8913

# Which board to work on: rev-b, rev-c, radio or pocket.
BOARD ?= rev-b

DOCKER = docker run --rm --platform linux/amd64 --user "$$(id -u):$$(id -g)" \
	--env BOARD=$(BOARD) --env HOME=/tmp --env PYTHONDONTWRITEBYTECODE=1 \
	--env KICAD9_SYMBOL_DIR=/usr/share/kicad/symbols \
	--env KICAD9_FOOTPRINT_DIR=/usr/share/kicad/footprints --volume "$(CURDIR):/work" --workdir /work
KICAD = $(DOCKER) $(KICAD_IMAGE)
KICAD_3D = $(DOCKER) $(KICAD_3D_IMAGE)

# The compiler and SDK for the radio board's firmware.
FIRMWARE_IMAGE := skywatch-radio-firmware

# The CAD library for the carrier's case. It needs a newer Python than the rest of the project.
CAD = BOARD=radio uv run --quiet --no-project --python 3.12 --with build123d==0.15.0 python
BLENDER ?= /Applications/Blender.app/Contents/MacOS/Blender

.PHONY: help check check-python check-board check-checker export generate images firmware case check-case case-images clean

help: ## List the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/' | expand -t 16

check: check-python check-rev-b check-rev-c check-radio check-pocket check-checker check-case ## Run every check

check-rev-%:
	$(MAKE) check-board BOARD=rev-$*

check-radio:
	$(MAKE) check-board BOARD=radio

check-pocket:
	$(MAKE) check-board BOARD=pocket

check-python: ## Lint and test the Python code
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest

check-board: ## Check one board's KiCad files, BOARD=rev-b, rev-c, radio or pocket
	$(KICAD) python3 scripts/validate.py

check-checker: ## Prove that check-board fails on deliberate mistakes
	$(KICAD) python3 -m unittest tests/kicad/test_checker.py

export: ## Write one board's files for the board maker to build/
	$(KICAD) python3 scripts/export.py

generate: ## Rewrite one board's KiCad files from its parts.json and layout
	$(KICAD) python3 scripts/generate.py

images: ## Render one board's docs/images from its KiCad files
	$(KICAD_3D) scripts/images.sh

firmware: ## Build the USB radio board's firmware to build/radio-firmware/
	docker build --quiet --tag $(FIRMWARE_IMAGE) firmware/radio-board
	docker run --rm --user "$$(id -u):$$(id -g)" --volume "$(CURDIR):/work" --workdir /work \
		$(FIRMWARE_IMAGE) firmware/radio-board/build.sh

case: ## Rewrite hardware/carrier/ from scripts/carrier_case.py
	$(CAD) scripts/carrier_case.py write

check-case: ## Check that everything fits in the carrier's case
	$(CAD) scripts/carrier_case.py check

case-images: case ## Render docs/images/carrier-*.jpg. Needs Blender, set BLENDER to its path.
	$(KICAD_3D) kicad-cli pcb export glb --force --subst-models --no-dnp --include-tracks \
		--include-zones --include-pads --include-silkscreen --include-soldermask \
		--output build/case/radio_board.glb hardware/radio-board/radio_board.kicad_pcb
	$(BLENDER) --background --factory-startup --python scripts/carrier_render.py

clean: ## Delete build/
	rm -rf build
