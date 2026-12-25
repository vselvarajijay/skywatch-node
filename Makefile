# Everything runs in the pinned KiCad image, so results do not depend on your machine.
# Needs Docker, uv and make.

KICAD_IMAGE := kicad/kicad:9.0.9@sha256:e638b79b0321f29395a5b783e94bb9f3c73303e8da15da27b8f5cb4b67a37729
# The same KiCad version with 3D part models, used only to render images.
KICAD_3D_IMAGE := kicad/kicad:9.0.9-full@sha256:f7d67c2bfff3733b84d5ef9b47eff152a69c1cd7ac1f8060bcc1d98a857a8913

DOCKER := docker run --rm --platform linux/amd64 --user "$$(id -u):$$(id -g)" \
	--env HOME=/tmp --env PYTHONDONTWRITEBYTECODE=1 \
	--env KICAD9_SYMBOL_DIR=/usr/share/kicad/symbols \
	--env KICAD9_FOOTPRINT_DIR=/usr/share/kicad/footprints --volume "$(CURDIR):/work" --workdir /work
KICAD := $(DOCKER) $(KICAD_IMAGE)
KICAD_3D := $(DOCKER) $(KICAD_3D_IMAGE)

.PHONY: help check check-python check-board check-checker export generate images clean

help: ## List the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/' | expand -t 16

check: check-python check-board check-checker ## Run every check

check-python: ## Lint and test the Python code
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest

check-board: ## Check the KiCad files against the rules, parts.json and the header
	$(KICAD) python3 scripts/validate.py

check-checker: ## Prove that check-board fails on deliberate mistakes
	$(KICAD) python3 -m unittest tests/kicad/test_checker.py

export: ## Write the board maker's files to build/
	$(KICAD) python3 scripts/export.py

generate: ## Rewrite the KiCad files from parts.json and layout.py
	$(KICAD) python3 scripts/generate.py

images: ## Render docs/images from the KiCad files
	$(KICAD_3D) scripts/images.sh

clean: ## Delete build/
	rm -rf build
