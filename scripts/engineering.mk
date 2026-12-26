# Review calculations only. These targets do not use the production export tools.
STUDY := build/six-layer
.PHONY: electronics-review
electronics-review: ## Recheck J3, power, gain control and voice against the reference circuit
	mkdir -p $(STUDY)/control
	$(KICAD) sh -ec 'for model in aircraft_review startup_options switch_options; do \
		python3 scripts/$$model.py --ngspice > $(STUDY)/control/$$model.txt; done; \
		for model in cc_review power_review switch_review voice_review if_threshold; do \
		python3 scripts/$$model.py > $(STUDY)/control/$$model.txt; done'
	uv run pytest -q tests/test_aircraft_review.py tests/test_startup_options.py \
		tests/test_switch_options.py tests/test_switch_review.py tests/test_cc_review.py \
		tests/test_power_review.py tests/test_voice_review.py tests/test_if_threshold.py

# Serial builds share one ESP-IDF cache. Archive the application image for each profile
# separately so the last build cannot overwrite the evidence from preceding builds.
C5_PROFILES := ble $(foreach mode,wifi both,$(addprefix $(mode)-,1 6 11 44 149 vary equal hop))
.PHONY: c5-review
c5-review: ## Compile the passive C5 diagnostic matrix and check timing and scoring offline
	mkdir -p $(STUDY)/c5
	uv run python scripts/scan_experiment.py > $(STUDY)/c5/timing.txt
	uv run pytest -q tests/test_reception_score.py tests/test_scan_experiment.py tests/test_scan_review.py
	@set -e; for profile in $(C5_PROFILES); do \
		echo "Compiling $$profile"; \
		$(MAKE) -f firmware/drone/bench.mk c5-bench PROFILE=$$profile > $(STUDY)/c5/$$profile.log 2>&1 || \
			{ tail -30 $(STUDY)/c5/$$profile.log; exit 1; }; \
		grep -Eq "^SKYWATCH_C5_BENCH:[^=]+=$$profile$$" build/c5-bench/CMakeCache.txt; \
		cp build/c5-bench/skywatch_drone.bin $(STUDY)/c5/$$profile.bin; \
	done

include scripts/isolation_audit.mk

.PHONY: six-layer six-layer-review
six-layer: ## Generate a separate six-layer comparison and check both boards
	$(KICAD) python3 scripts/six_layer.py

six-layer-review: isolation-audit ## Check return paths, drill overlap and 3.3 V drop on the generated study
	uv run scripts/six_layer_review.py
