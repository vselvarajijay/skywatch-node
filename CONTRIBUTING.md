# Contributing

The most useful contributions right now are a review by an electrical engineer, an [RF review of the USB radio board](hardware/radio-board/rf-review.md), and reports from built boards.

## Before a pull request

You need Docker, make and [uv](https://docs.astral.sh/uv/).

```
make check
make export
```

Both must succeed. The first run downloads about 0.5 GB of KiCad.

## Changing the board

1. Edit `hardware/sensor-board/parts.json` for parts and connections, or `scripts/layout.py` for positions and tracks. Do not edit the KiCad files or images by hand.
2. Run `make generate check images`. `make images` downloads a larger KiCad image, about 1.1 GB.
   For Rev C, edit the files in `hardware/sensor-board-rev-c/` and `scripts/layout_rev_c.py`, and add `BOARD=rev-c`. For the USB radio board, use `hardware/radio-board/`, `scripts/layout_radio.py` and `scripts/airband_block.py` with `BOARD=radio`.
3. Commit the KiCad files and images with your change.
4. Check new part numbers, pinouts and limits against the datasheet, and link it.

Do not silence a rule error. Fix the cause. If a finding is truly intended, add it to `ACCEPTED_ERC` in `scripts/validate.py` with the exact pins and the reason, and explain it in the board README.

## Writing

Say plainly what was tested, on what hardware. Label estimates. Do not describe the project as certified or fit for any safety use.

By contributing, you agree that your work is under the license of the folder it goes in. See [LICENSE](LICENSE).
