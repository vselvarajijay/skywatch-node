#!/bin/sh
# Run a KiCad command again if KiCad itself crashes, at most twice.
# KiCad 9.0.9 sometimes ends with a segmentation fault on GitHub's machines. A shell reports a
# crash as 128 + the signal: 139 segmentation fault, 134 abort, 135 bus error. Every other exit
# code is an answer, so a check that ran and failed is never repeated.
for attempt in 1 2 3; do
	"$@"
	code=$?
	case $code in
	134 | 135 | 139) echo "KiCad CRASHED with exit code $code, attempt $attempt of 3: $*" >&2 ;;
	*) exit $code ;;
	esac
done
exit $code
