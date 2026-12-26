# Include after the pinned KICAD command in Makefile.
ISOLATION_BOARD := hardware/skywatch_receiver.kicad_pcb
ISOLATION_TRIAL := build/six-layer/$(ISOLATION_BOARD)
ISOLATION_OUT := build/isolation-audit

.PHONY: isolation-audit
isolation-audit: ## Compare ground, reference coverage and spacing of the saved four- and six-layer boards
	@test -s $(ISOLATION_TRIAL) || { echo "Build the six-layer trial first"; exit 1; }
	$(KICAD) python3 scripts/isolation_extract.py $(ISOLATION_BOARD) $(ISOLATION_OUT)/control.json
	$(KICAD) python3 scripts/isolation_extract.py $(ISOLATION_TRIAL) $(ISOLATION_OUT)/trial.json
	uv run scripts/isolation_analysis.py control $(ISOLATION_BOARD)
	uv run scripts/isolation_analysis.py trial $(ISOLATION_TRIAL)
	uv run scripts/isolation_map.py
