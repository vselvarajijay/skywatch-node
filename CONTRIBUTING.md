# Contributing

**[Rev D](README.md) is the current board and the one to review.** It has not been built, so careful reading is worth more now than hardware.

## Review the board

Start with the [review brief](hardware/rf-review.md). RF, power and assembly experience is what we need most. [Open a design review issue](https://github.com/vselvarajijay/skywatch-node/issues/new?template=design-review.yml) with the area, your concern, the evidence and a fix if you have one. You don't need to install anything, and you don't need to send code.

## Without RF experience or hardware

| You can | Where to start |
|---|---|
| Check a part against its datasheet: pinout, limits, footprint, whether it is still made | [parts-list.csv](hardware/parts-list.csv), [parts.json](hardware/parts.json) and the [schematic](docs/images/schematic.pdf). A web browser is enough |
| Check the arithmetic in a study | [Rev D studies](docs/rev-d/README.md). Most name the script in [scripts/](scripts/) that they come from |
| Run the simulated receiver and report what breaks | [Try it without hardware](README.md#try-it-without-hardware) |
| Improve an SDK or build a small app on it | [sdk/](sdk/). They all work against the simulator or saved messages |
| Work on the firmware's shared code | [firmware/README.md](firmware/README.md). Its tests run on your computer |
| Check the case for fit, printing and assembly | [Case](hardware/README.md#case) |
| Point out what confused you | An issue is enough. If a page lost you, it will lose others |

With an ESP32-C5 development kit, which costs far less than the board, you can run [bench test 6](audit/TEST_PLAN.md#bench-tests). It decides whether one radio can serve phones and hear drones.

If your work changes the design, the documents or a test, add yourself to [CONTRIBUTORS.md](CONTRIBUTORS.md).

## Before a pull request

For a change to the documents, nothing needs to be installed. GitHub runs the checks. For anything else:

You need Docker, make, [uv](https://docs.astral.sh/uv/), CMake, Ninja, a C++20 compiler and Node.js 24. `make check` must succeed, and `make firmware` if you changed the firmware. The first run downloads about 0.5 GB of KiCad, and the firmware build another 5 GB.

## Changing the board

1. Edit `hardware/parts.json` for parts and connections, or `scripts/layout.py`, `scripts/airband_block.py` and the routing files for positions and tracks. Do not edit the KiCad files or images by hand.
2. Run `make generate check images`. `make images` downloads a larger KiCad image, about 1.1 GB.
3. Add the date, your name and the change to `hardware/CHANGES.txt`. Then commit the KiCad files, the parts list and the images with it.
4. Check new part numbers, pinouts and limits against the datasheet, and link it.

Do not silence a rule error or loosen a limit in `scripts/simulate.py` to get a pass. Fix the cause, or document the exact exception and the reason.

## Changing a message

1. Edit [`docs/protocol.md`](docs/protocol.md) and `firmware/core/protocol.*`. New fields go at the end of a message. Anything else needs a new protocol version.
2. Add an example to `firmware/host/vectors.cpp` and run `make vectors`.
3. Change every SDK. Their tests fail until they agree with the new examples.

## Writing

Say plainly what was tested, on what hardware. Label estimates. Do not describe the project as certified or fit for any safety use.

## License

By contributing, you agree that your work is under the license of the part you change: [CERN-OHL-P-2.0](hardware/LICENSE) for the hardware, [Apache-2.0](LICENSE) for everything else. [LICENSING.md](LICENSING.md) says which files are hardware.

The scripts that generate the board are Apache-2.0 and the KiCad files they write are CERN-OHL-P-2.0, so a board change is under both.

If you add something made by someone else, name its source and license in LICENSING.md. Don't copy a footprint, symbol or model whose license you can't name.
