"""Write the KiCad schematic from parts.json and layout.py.

Every pin gets a short wire and a net label, so the drawing carries the same
connections as parts.json and nothing else.
"""

import math
import os
import re
import uuid
from pathlib import Path

import layout
from parts import BOARD_NAME, HARDWARE_DIR

FILE_VERSION = "20250114"  # KiCad 9
SYMBOL_DIR_VARIABLE = "KICAD9_SYMBOL_DIR"
# Symbols and footprints that KiCad does not have live in the board's own folder.
OWN_LIBRARY = "skywatch"

GRID = 1.27
WIRE_LENGTH = 2.54
# Vertical distance from a symbol's centre to its value text.
VALUE_OFFSET = {
    "J1": -27.94,
    "U1": 0,
    "U2": -20.32,
    "U8": -30.48,
    "U22": -48.26,
    "U24": -31.75,
    "U28": -25.4,
}
VALUE_OFFSET_TWO_PINS = -3.81
VALUE_OFFSET_DEFAULT = -13.97


def stable_uuid(name):
    """The same name always gives the same id, so regenerating gives small diffs."""
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"skywatch_receiver/{name}")


def uuid_field(name):
    return f'(uuid "{stable_uuid(name)}")'


ROOT_ID = stable_uuid("root")


# --- KiCad's file format: nested lists in brackets ---------------------------


def parse(text):
    stack = [[]]
    for token in re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()]+', text):
        if token == "(":
            stack.append([])
        elif token == ")":
            finished = stack.pop()
            stack[-1].append(finished)
        else:
            stack[-1].append(token)
    return stack[0][0]


def dump(node):
    return node if isinstance(node, str) else "(" + " ".join(map(dump, node)) + ")"


def children(node, name):
    return [item for item in node if isinstance(item, list) and item[0] == name]


def load_symbol(symbol_id):
    """Copy one symbol out of KiCad's own library."""
    library, name = symbol_id.split(":")
    libraries = HARDWARE_DIR if library == OWN_LIBRARY else Path(os.environ[SYMBOL_DIR_VARIABLE])
    library_file = libraries / f"{library}.kicad_sym"
    for symbol in children(parse(library_file.read_text()), "symbol"):
        if symbol[1] == f'"{name}"':
            if children(symbol, "extends"):
                raise ValueError(f"{symbol_id} extends another symbol, which is not supported")
            return ["symbol", f'"{symbol_id}"', *symbol[2:]]
    raise ValueError(f"{symbol_id} is not in the KiCad library")


def symbol_pins(symbol):
    """Return {pin number: (x, y, angle)}."""
    pins = {}
    for unit in children(symbol, "symbol"):
        for pin in children(unit, "pin"):
            _, x, y, angle = children(pin, "at")[0]
            number = children(pin, "number")[0][1].strip('"')
            pins[number] = (float(x), float(y), int(float(angle)))
    return pins


def unconnected_net(ref, number, symbol):
    """The net name KiCad gives a pin that is deliberately left unconnected."""
    for unit in children(symbol, "symbol"):
        for pin in children(unit, "pin"):
            if children(pin, "number")[0][1].strip('"') == number:
                name = children(pin, "name")[0][1].strip('"').replace("/", "{slash}")
                return f"unconnected-({ref}-{name}-Pad{number})"
    raise ValueError(f"{ref} has no pin {number}")


# --- Drawing -----------------------------------------------------------------


def on_grid(value):
    return round(value / GRID) * GRID


def text_effects(hidden=False, left=False):
    justify = " (justify left)" if left else ""
    return f"(effects (font (size 1.27 1.27)){justify}{' (hide yes)' if hidden else ''})"


def field(name, value, x, y, angle=0, hidden=False, left=False):
    effects = text_effects(hidden, left)
    return f'(property "{name}" "{value}" (at {x:.2f} {y:.2f} {angle}) {effects})'


def field_positions(ref, symbol_id, pin_count, x, y, rotation):
    """Return (reference position, value position, left aligned)."""
    if symbol_id in ("Device:R", "Device:C") and rotation == 0:
        return (x + 3.2, y - 1.27), (x + 3.2, y + 1.27), True
    default = VALUE_OFFSET_TWO_PINS if pin_count == 2 else VALUE_OFFSET_DEFAULT
    value_x = x - 17.78 if ref == "U1" else x
    value_y = y + VALUE_OFFSET.get(ref, default)
    return (value_x, value_y - 2.0), (value_x, value_y), False


def draw_symbol(ref, symbol_id, symbol, part, x, y, rotation):
    """Draw one symbol. part is None for a power flag."""
    pins = symbol_pins(symbol)
    reference_at, value_at, left = field_positions(ref, symbol_id, len(pins), x, y, rotation)
    text_angle = 90 if rotation == 90 else 0
    value = part.value if part else symbol_id.split(":")[1]
    fields = [
        field("Reference", ref, *reference_at, text_angle, hidden=part is None, left=left),
        field("Value", value, *value_at, text_angle, left=left),
        field("Footprint", part.footprint if part else "", x, y, hidden=True),
        field("Datasheet", "", x, y, hidden=True),
    ]
    if part:
        fields.append(field("MPN", part.mpn, x, y, hidden=True))
        fields.append(field("LCSC", part.lcsc, x, y, hidden=True))
        fields.append(field("Manufacturer", part.manufacturer, x, y, hidden=True))
        notes = f"Sold by {part.source}" if part.source else ""
        fields.append(field("Notes", notes, x, y, hidden=True))
    pin_ids = [f'(pin "{number}" {uuid_field(ref + "p" + number)})' for number in pins]
    return (
        f'(symbol (lib_id "{symbol_id}") (at {x:.2f} {y:.2f} {rotation}) (unit 1)'
        f" (in_bom {'yes' if part and part.assembled else 'no'}) (on_board yes)"
        f" (dnp {'no' if part is None or part.fitted else 'yes'})"
        f" {uuid_field('s' + ref)} {' '.join(fields + pin_ids)}"
        f' (instances (project "{BOARD_NAME}" (path "/{ROOT_ID}" (reference "{ref}") (unit 1)))))'
    )


def pin_on_sheet(pin, x, y, rotation):
    """Return the pin's end on the sheet and the direction pointing away from the symbol."""
    pin_x, pin_y, pin_angle = pin
    turn = math.radians(rotation)
    sheet_x = x + pin_x * math.cos(turn) - pin_y * math.sin(turn)
    sheet_y = y - (pin_x * math.sin(turn) + pin_y * math.cos(turn))
    away = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[(pin_angle + rotation) % 360]
    return sheet_x, sheet_y, away


def draw_connection(ref, number, net, x, y, away):
    """Draw a wire stub with a net label, or a no-connect mark."""
    key = ref + number
    if net is None:
        return [f"(no_connect (at {x:.2f} {y:.2f}) {uuid_field('nc' + key)})"]
    end_x, end_y = x + away[0] * WIRE_LENGTH, y + away[1] * WIRE_LENGTH
    angle = {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[away]
    justify = "left" if angle in (0, 90) else "right"
    return [
        f"(wire (pts (xy {x:.2f} {y:.2f}) (xy {end_x:.2f} {end_y:.2f}))"
        f" (stroke (width 0) (type default)) {uuid_field('w' + key)})",
        f'(global_label "{net}" (shape passive) (at {end_x:.2f} {end_y:.2f} {angle})'
        f" (effects (font (size 1.27 1.27)) (justify {justify})) {uuid_field('l' + key)})",
    ]


def draw_note(index, text, x, y):
    return (
        f'(text "{text}" (at {x} {y} 0) (effects (font (size 1.8 1.8)) (justify left))'
        f" {uuid_field(f't{index}')})"
    )


def write_library_tables(parts, directory):
    """Tell KiCad where the libraries are, using its own folder variables."""
    symbols = {part.symbol.split(":")[0] for part in parts.values()} | {"power"}
    footprints = {part.footprint.split(":")[0] for part in parts.values()}
    footprints.add(layout.MOUNTING_HOLE_FOOTPRINT.split(":")[0])
    tables = (
        ("sym_lib_table", symbols, "${KICAD9_SYMBOL_DIR}/%s.kicad_sym", ".kicad_sym"),
        ("fp_lib_table", footprints, "${KICAD9_FOOTPRINT_DIR}/%s.pretty", ".pretty"),
    )
    for table, libraries, shared, suffix in tables:
        own = f"${{KIPRJMOD}}/{OWN_LIBRARY}{suffix}"
        rows = [
            f'  (lib (name "{name}")(type "KiCad")'
            f'(uri "{own if name == OWN_LIBRARY else shared % name}")(options "")(descr ""))'
            for name in sorted(libraries)
        ]
        text = "\n".join([f"({table}", "  (version 7)", *rows, ")"]) + "\n"
        (Path(directory) / table.replace("_", "-")).write_text(text)


def write_schematic(revision, parts, path):
    symbols = {}
    items = []

    def add(ref, symbol_id, part, nets, position, rotation=0):
        symbol = symbols.setdefault(symbol_id, load_symbol(symbol_id))
        x, y = map(on_grid, position)
        items.append(draw_symbol(ref, symbol_id, symbol, part, x, y, rotation))
        for number, pin in symbol_pins(symbol).items():
            pin_x, pin_y, away = pin_on_sheet(pin, x, y, rotation)
            if part is None:
                away = (0, 1)  # a power flag's wire leaves downwards
            items.extend(draw_connection(ref, number, nets.get(number), pin_x, pin_y, away))

    for ref, part in parts.items():
        rotation = layout.SYMBOL_ROTATIONS.get(ref, 0)
        add(ref, part.symbol, part, part.pins, layout.SYMBOL_POSITIONS[ref], rotation)
    for ref, (net, position) in layout.POWER_FLAGS.items():
        add(ref, "power:PWR_FLAG", None, {"1": net}, position)
    for index, note in enumerate(layout.SHEET_NOTES):
        items.append(draw_note(index, *note))

    notes = " ".join(f'(comment {n} "{note}")' for n, note in enumerate(layout.LICENSE_NOTES, 1))
    header = (
        f'(kicad_sch (version {FILE_VERSION}) (generator "skywatch-node")'
        f' (uuid "{ROOT_ID}") (paper "{layout.PAPER}")'
        f' (title_block (title "{layout.TITLE}") (date "{layout.DATE}") (rev "{revision}") {notes})'
        f" (lib_symbols {' '.join(map(dump, symbols.values()))})"
    )
    footer = '(sheet_instances (path "/" (page "1"))))'
    Path(path).write_text("\n".join([header, *items, footer]) + "\n")
