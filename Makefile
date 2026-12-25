# Everything runs in the pinned KiCad image, so results do not depend on your machine.
# Needs Docker and make.

KICAD_IMAGE := kicad/kicad:9.0.9@sha256:e638b79b0321f29395a5b783e94bb9f3c73303e8da15da27b8f5cb4b67a37729

DOCKER := docker run --rm --platform linux/amd64 --user "$$(id -u):$$(id -g)" \
	--env HOME=/tmp --env PYTHONDONTWRITEBYTECODE=1 \
	--env KICAD9_SYMBOL_DIR=/usr/share/kicad/symbols \
	--env KICAD9_FOOTPRINT_DIR=/usr/share/kicad/footprints --volume "$(CURDIR):/work" --workdir /work
KICAD := $(DOCKER) $(KICAD_IMAGE)

.PHONY: help generate

help: ## List the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/' | expand -t 16

generate: ## Rewrite the KiCad files from parts.json and layout.py
	$(KICAD) python3 scripts/generate.py
