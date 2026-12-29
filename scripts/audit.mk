# RF coexistence audit. See audit/TEST_PLAN.md.
#
# Tier 1 needs the pinned KiCad image and uv. Tiers 2 and 3 need the audit image, which builds on
# amd64 and arm64: make audit-image (about 5 minutes) or make audit-image-palace (about 25).

AUDIT_IMAGE ?= skywatch-audit
AUDIT_WORK := build/audit
# Solvers that run side by side. Each uses AUDIT_THREADS cores.
AUDIT_THREADS ?= 4
AUDIT_RUN = $(RUN) --env PYTHONPATH=/work/audit --env AUDIT_THREADS=$(AUDIT_THREADS) \
	--env PYTHONDONTWRITEBYTECODE=1 --workdir /work
AUDIT = $(AUDIT_RUN) $(AUDIT_IMAGE)
AUDIT_PALACE = $(AUDIT_RUN) $(AUDIT_IMAGE)-palace
AUDIT_KICAD = $(DOCKER) --env PYTHONPATH=/work/audit $(KICAD_IMAGE) sh scripts/retry_crash.sh
AUDIT_PYTHON = PYTHONPATH=audit uv run --quiet --no-project --python 3.13 \
	--with-requirements audit/requirements-tier1.txt python
# GATE=new fails only for problems that BASE or BASELINE doesn't have. The default fails for all.
AUDIT_REPORT = $(AUDIT_PYTHON) -m rfaudit.run $(if $(BASE),--base $(BASE)) \
	$(if $(BASELINE),--baseline $(BASELINE)) $(if $(GATE),--gate $(GATE))

.PHONY: audit audit-extract audit-faults audit-image audit-image-palace audit-solvers \
	audit-tier2 audit-tier2-sims audit-tier3 audit-tier3-sims audit-antennas audit-noise

audit: audit-extract ## Tier 1: ERC, DRC, RF layout, impedance and the coexistence matrix
	$(AUDIT_REPORT) --tier 1

audit-extract:
	$(AUDIT_KICAD) python3 -m rfaudit.kicad_checks hardware $(AUDIT_WORK)

audit-faults: ## Prove the audit catches five injected faults. Run `make audit` first
	$(AUDIT_KICAD) python3 -m rfaudit.faults hardware $(AUDIT_WORK)/faults
	$(AUDIT_PYTHON) -m pytest -q -c audit/tests/pytest.ini audit/tests

audit-image: ## Build the image with openEMS, FastHenry, FasterCap, Elmer, GNU Radio and the rest
	docker build --target audit --tag $(AUDIT_IMAGE) --file audit/Dockerfile .

audit-image-palace: ## The same image with Palace, for tier 3
	docker build --target audit-palace --tag $(AUDIT_IMAGE)-palace --file audit/Dockerfile .

audit-solvers: ## Check every solver against an answer known from theory
	@# A wrong solver does not stop make here. The report shows it as FAIL, and that blocks.
	-$(AUDIT) sh -ec 'python -m rfaudit.solvers fasthenry fastercap ngspice elmer & a=$$!; \
		python -m rfaudit.solvers openems-line & b=$$!; \
		python -m rfaudit.solvers openems-dipoles & c=$$!; wait $$a; wait $$b; wait $$c'

audit-tier2: audit-extract audit-tier2-sims ## Tier 2: feeds, filters, extraction and thermal
	$(AUDIT_REPORT) --tier 2

# $(call stale,name,command): solve again unless the cached result fits this board, code and limits.
# A failed solver does not stop the others. Its result stays missing or STALE, and that blocks.
stale = $(AUDIT_PYTHON) -m rfaudit.run --fresh $(1) && echo "$(1): cached" || $(2) || echo "$(1): FAILED"

audit-tier2-sims:
	mkdir -p audit/results
	@$(call stale,circuits,$(AUDIT) python -m rfaudit.sim_circuits)
	@$(call stale,thermal,$(AUDIT) python -m rfaudit.sim_thermal)
	@$(call stale,extraction,$(AUDIT) python -m rfaudit.sim_extraction)
	@$(call stale,feeds,$(AUDIT) sh -ec '/usr/bin/python3 -m rfaudit.crop_feed \
		hardware/skywatch_receiver.kicad_pcb $(AUDIT_WORK)/feeds && python -m rfaudit.sim_feeds')

audit-tier3: audit-extract audit-tier2-sims audit-tier3-sims ## Tier 3: everything, over an hour
	$(AUDIT_REPORT) --tier 3

audit-antennas:
	@$(call stale,coupling,$(AUDIT) sh -ec 'for mesh in 4 5; do \
		python -m rfaudit.sim_antennas antennas --mesh $$mesh; done; \
		python -m rfaudit.sim_antennas finish')

audit-noise:
	@$(call stale,noise,$(AUDIT) sh -ec 'for mesh in 2 3; do for net in buck lo i2s_bit_clock usb; do \
		python -m rfaudit.sim_antennas noise --mesh $$mesh --only $$net; done; done; \
		python -m rfaudit.sim_antennas finish-noise')

# Radio and sweeps read the coupling, so they come after it.
audit-tier3-sims: audit-solvers audit-antennas audit-noise
	@$(call stale,thermal_fine,$(AUDIT) python -m rfaudit.sim_thermal --fine)
	@$(call stale,radio,$(AUDIT) python -m rfaudit.sim_radio)
	@$(call stale,sweeps,$(AUDIT) python -m rfaudit.sim_sweeps)
	@$(call stale,critical,$(AUDIT_PALACE) python -m rfaudit.sim_critical)

.PHONY: audit-report
audit-report:
	$(AUDIT_REPORT) --tier $(or $(TIER),1)
