"""The order's lists must be refused when anything in them is missing or wrong."""

from dataclasses import replace

import order
import pytest
from parts import load_design

_, PARTS = load_design()


@pytest.fixture
def bom():
    """The BOM as it should be, one line per part number."""
    lines = {}
    for part in PARTS.values():
        if part.assembled:
            lines.setdefault(part.mpn, []).append(part.ref)
    return [
        {"*Designator": ",".join(refs), "*Qty": str(len(refs)), "*Mfg Part #": mpn}
        for mpn, refs in lines.items()
    ]


@pytest.fixture
def placement(bom):
    return [{"Designator": ref} for row in bom for ref in order.designators(row)]


def test_complete_lists_pass(bom, placement):
    assert order.bom_problems(bom, PARTS) == []
    assert order.placement_problems(placement, bom) == []


@pytest.mark.parametrize("column", ["*Designator", "*Qty", "*Mfg Part #"])
@pytest.mark.parametrize("value", ["", " ", None])
def test_an_empty_field_fails(bom, column, value):
    bom[3][column] = value
    assert any("missing" in problem for problem in order.bom_problems(bom, PARTS))


@pytest.mark.parametrize("value", ["TBD", "~", "n/a", "?"])
def test_a_placeholder_is_no_part_number(bom, value):
    bom[0]["*Mfg Part #"] = value
    assert any("part number is missing" in p for p in order.bom_problems(bom, PARTS))


@pytest.mark.parametrize("quantity", ["0", "-1", "2.5", "99", "two"])
def test_a_wrong_quantity_fails(bom, quantity):
    bom[0]["*Qty"] = quantity
    assert order.bom_problems(bom, PARTS)


def test_a_missing_column_fails(bom):
    for row in bom:
        del row["*Mfg Part #"]
    assert len(order.bom_problems(bom, PARTS)) >= len(bom)


def test_a_missing_line_fails(bom):
    gone = order.designators(bom.pop())
    problems = order.bom_problems(bom, PARTS)
    assert problems == [f"{ref} is not in the BOM" for ref in sorted(gone)]


def test_a_part_without_a_number_in_the_design_fails(bom):
    # Such a part disappears from the BOM without a word.
    parts = PARTS | {"R999": replace(PARTS["R14"], ref="R999", mpn="")}
    assert order.bom_problems(bom, parts) == ["R999 is not in the BOM"]


def test_a_repeated_part_and_a_wrong_number_fail(bom):
    bom.append(dict(bom[0]))
    bom[1]["*Mfg Part #"] = "WRONG-1"
    problems = "\n".join(order.bom_problems(bom, PARTS))
    assert "more than once" in problems
    assert "WRONG-1" in problems


def test_positions_must_match_the_bom(bom, placement):
    missing = placement.pop()["Designator"]
    placement.append({"Designator": "TP1"})
    assert order.placement_problems(placement, bom) == [
        f"{missing} is in the BOM but has no position",
        "TP1 has a position but is not in the BOM",
    ]


def test_placement_has_the_middle_and_the_origin():
    row = {"Ref": "U40", "Package": "ESP32", "PosX": "110.0", "PosY": "-174.25"}
    row |= {"Rot": "180", "Side": "top", "Val": "ESP32-S3"}
    (result,) = order.placement_rows([row], {"U40": (110.0, -170.63)})
    assert result["Mid Y"] == "-170.630mm"
    assert result["Ref Y"] == "-174.250mm"
    assert (result["TB"], result["Rotation"]) == ("T", "180.0")
