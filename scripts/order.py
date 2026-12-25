"""Check the lists for the board maker, and write them the way PCBWay wants them.

Plain Python without KiCad, so that tests/test_order.py can try it on broken lists.
"""

import re

DESIGNATOR, QUANTITY, PART_NUMBER = "*Designator", "*Qty", "*Mfg Part #"
PLACEHOLDERS = {"", "~", "-", "?", "N/A", "NA", "NONE", "TBD", "TODO"}

# The columns of PCBWay's sample. Mid is the middle of the part's pads, Ref KiCad's origin.
PLACEMENT_COLUMNS = (
    *("Designator", "Footprint", "Mid X", "Mid Y", "Ref X", "Ref Y", "TB", "Rotation"),
    "Comment",
)


def designators(row):
    return [ref.strip() for ref in (row.get(DESIGNATOR) or "").split(",") if ref.strip()]


def bom_problems(rows, parts):
    """Every part to be fitted must be in the BOM once, with its quantity and part number."""
    problems, listed = [], {}
    for line, row in enumerate(rows, start=1):
        refs = designators(row)
        name = f"BOM line {line} ({', '.join(refs) or 'no designator'})"
        if not refs:
            problems.append(f"{name}: the designator is missing")
        quantity = (row.get(QUANTITY) or "").strip()
        if not re.fullmatch(r"[1-9]\d*", quantity):
            problems.append(f"{name}: the quantity is missing or no number: {quantity!r}")
        elif int(quantity) != len(refs):
            problems.append(f"{name}: quantity {quantity} for {len(refs)} designators")
        number = (row.get(PART_NUMBER) or "").strip()
        if number.upper() in PLACEHOLDERS:
            problems.append(f"{name}: the manufacturer part number is missing")
        for ref in refs:
            if ref in listed:
                problems.append(f"{ref} is in the BOM more than once")
            listed[ref] = number

    # A part without a number in parts.json is not "assembled", so ask for every fitted part
    # except bare test points.
    wanted = {ref: p for ref, p in parts.items() if p.fitted and p.symbol != "Connector:TestPoint"}
    for ref in sorted(wanted.keys() - listed.keys()):
        problems.append(f"{ref} is not in the BOM")
    for ref in sorted(listed.keys() - wanted.keys()):
        problems.append(f"{ref} is in the BOM, but it is not a part to fit")
    for ref in sorted(wanted.keys() & listed.keys()):
        if listed[ref] != wanted[ref].mpn:
            problems.append(f"{ref}: BOM has {listed[ref]!r}, parts.json {wanted[ref].mpn!r}")
    return problems


def placement_problems(placement, bom):
    """The placement file must hold exactly the BOM's parts."""
    placed = [row["Designator"] for row in placement]
    listed = {ref for row in bom for ref in designators(row)}
    problems = [
        f"{ref} is placed more than once" for ref in {r for r in placed if placed.count(r) > 1}
    ]
    problems += [f"{ref} is in the BOM but has no position" for ref in sorted(listed - set(placed))]
    problems += [
        f"{ref} has a position but is not in the BOM" for ref in sorted(set(placed) - listed)
    ]
    return problems


def placement_rows(origins, middles):
    """Turn KiBot's rows into PCBWay's. `middles` is {ref: (x, y)} in mm."""
    rows = []
    for row in origins:
        ref = row["Ref"]
        x, y = middles[ref]
        values = (
            *(ref, row["Package"], f"{x:.3f}mm", f"{y:.3f}mm"),
            *(f"{float(row['PosX']):.3f}mm", f"{float(row['PosY']):.3f}mm"),
            *({"top": "T", "bottom": "B"}[row["Side"]], f"{float(row['Rot']):.1f}", row["Val"]),
        )
        rows.append(dict(zip(PLACEMENT_COLUMNS, values, strict=True)))
    return rows
