#!/bin/sh
# A tag that changes with what the solver image is built from.
set -e
cd "$(dirname "$0")"
cat Dockerfile requirements.txt | sha256sum | cut -c1-16
