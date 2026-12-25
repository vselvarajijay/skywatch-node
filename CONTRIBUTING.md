# Contributing

The most useful contributions right now are an [RF review](hardware/rf-review.md), a review by an electrical engineer, and reports from built boards.

You need Docker, make, [uv](https://docs.astral.sh/uv/), CMake, Ninja, a C++20 compiler and Node.js 24. Before a pull request, `make check` must succeed, and `make firmware` if you changed the firmware. The first run downloads about 0.5 GB of KiCad, and the firmware build another 5 GB.

## Changing the board

1. Edit `hardware/parts.json` for parts and connections, or `scripts/layout.py`, `scripts/airband_block.py` and the routing files for positions and tracks. Do not edit the KiCad files or images by hand.
2. Run `make generate check images`. `make images` downloads a larger KiCad image, about 1.1 GB.
3. Commit the KiCad files, the parts list and the images with your change.
4. Check new part numbers, pinouts and limits against the datasheet, and link it.

Do not silence a rule error or loosen a limit in `scripts/simulate.py` to get a pass. Fix the cause, or document the exact exception and the reason.

## Changing a message

1. Edit [`docs/protocol.md`](docs/protocol.md) and `firmware/core/protocol.*`. New fields go at the end of a message. Anything else needs a new protocol version.
2. Add an example to `firmware/host/vectors.cpp` and run `make vectors`.
3. Change every SDK. Their tests fail until they agree with the new examples.

## Writing

Say plainly what was tested, on what hardware. Label estimates. Do not describe the project as certified or fit for any safety use.

By contributing, you agree that your work is under the license of the folder it goes in. See [LICENSE](LICENSE).
