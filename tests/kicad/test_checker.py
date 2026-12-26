"""Prove the checker catches mistakes. Runs inside KiCad's Python with `make check-checker`."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from parts import BOARD_NAME, HARDWARE_DIR  # noqa: E402
from validate import validate  # noqa: E402

NETS = "pin nets match in parts.json, schematic and board"
DESIGN_RULES = "KiCad design rules"


class CheckerCatchesMistakes(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "hardware"
        shutil.copytree(HARDWARE_DIR, self.directory)

    def edit(self, suffix, change):
        file = self.directory / f"{BOARD_NAME}{suffix}"
        before = file.read_text()
        after = change(before)
        self.assertNotEqual(before, after, "the test changed nothing")
        file.write_text(after)

    def validate(self, *names):
        """Run only the checks a test is about. They take seconds each."""
        return validate(self.directory, self.directory / "parts.json", names)

    def test_unchanged_copy_passes(self):
        self.assertFalse(any(self.validate(NETS, DESIGN_RULES).values()))

    def test_missing_trace_with_correct_pin_nets(self):
        def cut_trace(text):
            number = re.search(r'\(net (\d+) "ADSB_RF"\)', text)[1]
            segments = re.findall(r"\n\t\(segment\n.*?\n\t\)", text, re.S)
            trace = next(s for s in segments if f"(net {number})" in s)
            return text.replace(trace, "", 1)

        self.edit(".kicad_pcb", cut_trace)
        results = self.validate(NETS, DESIGN_RULES)
        self.assertFalse(results[NETS])
        self.assertIn("ADSB_RF", "\n".join(results[DESIGN_RULES]))

    def test_command_fails_on_swapped_nets(self):
        self.swap_receiver_pins_in_parts_file()
        command = [sys.executable, ROOT / "scripts/validate.py", "--directory", self.directory]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(1, result.returncode)
        self.assertIn(f"FAIL {NETS}", result.stdout)

    def swap_receiver_pins_in_parts_file(self):
        file = self.directory / "parts.json"
        design = json.loads(file.read_text())
        pins = design["parts"]["U7"]["pins"]
        pins["11"], pins["12"] = pins["12"], pins["11"]
        file.write_text(json.dumps(design))

    def test_swapped_nets_in_parts_file(self):
        self.swap_receiver_pins_in_parts_file()
        problems = self.validate(NETS)[NETS]
        self.assertEqual(4, len(problems), problems)  # two pins, schematic and board

    def test_swapped_nets_on_board(self):
        def swap_sda_and_scl(text):
            swap = {"SDA": "SCL", "SCL": "SDA"}
            chip = next(f for f in text.split("\n\t(footprint ") if '"Reference" "U7"' in f)
            swapped = re.sub(r'(\(net \d+ )"(SDA|SCL)"', lambda m: f'{m[1]}"{swap[m[2]]}"', chip)
            return text.replace(chip, swapped)

        self.edit(".kicad_pcb", swap_sda_and_scl)
        results = self.validate(NETS, DESIGN_RULES)
        self.assertTrue(results[NETS])
        self.assertTrue(results[DESIGN_RULES])

    def test_swapped_nets_in_schematic(self):
        def swap(text):
            return text.replace('"SDA"', '"X"').replace('"SCL"', '"SDA"').replace('"X"', '"SCL"')

        # Swapping both labels everywhere keeps the drawing consistent, so only
        # the comparison with parts.json and the board can notice.
        self.edit(".kicad_sch", swap)
        self.assertTrue(self.validate(NETS)[NETS])


if __name__ == "__main__":
    unittest.main()
