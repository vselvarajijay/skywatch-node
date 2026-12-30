# Inputs of tools/render/scene.py and tools/build_current.py. Run it from the repository root:
#     make -f <pages>/tools/render/board.mk board-inputs
include Makefile
SITE = build/site-render
.PHONY: board-inputs
board-inputs:
	mkdir -p $(SITE)/layers
	$(KICAD_3D) kicad-cli pcb export glb --force --subst-models --no-dnp --include-tracks \
		--include-pads --include-silkscreen --include-soldermask \
		--output $(SITE)/board.glb hardware/skywatch_receiver.kicad_pcb
	$(KICAD) sh -ec 'for l in F.Cu In1.Cu In2.Cu B.Cu; do kicad-cli pcb export svg --mode-single \
		--layers $$l,Edge.Cuts --page-size-mode 2 --exclude-drawing-sheet \
		--output $(SITE)/layers/$$l.svg hardware/skywatch_receiver.kicad_pcb; done'
