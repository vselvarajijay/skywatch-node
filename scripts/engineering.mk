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
