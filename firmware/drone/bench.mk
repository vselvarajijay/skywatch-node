# Run from the repository root. Share the pinned ESP-IDF image with the release build.
include Makefile
PROFILE ?= both-hop
.PHONY: c5-bench
c5-bench:
	mkdir -p build/c5-bench
	$(RUN) --env IDF_COMPONENT_MANAGER=0 --workdir /work/firmware/drone $(IDF_IMAGE) \
		idf.py -B /work/build/c5-bench -D SDKCONFIG=/work/build/c5-bench/sdkconfig \
		-D SKYWATCH_C5_BENCH=$(PROFILE) build
