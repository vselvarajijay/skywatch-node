"""Write the KiCad board from parts.json and layout.py. Runs inside KiCad's Python."""

import os
from pathlib import Path

import layout
import pcbnew
from artwork import polygons
from schematic import load_symbol, stable_uuid, unconnected_net

FOOTPRINT_DIR_VARIABLE = "KICAD9_FOOTPRINT_DIR"
OUTLINE_WIDTH = 0.1
MIN_TEXT_THICKNESS = 0.15

# KiCad keeps the board's colours in its layer stack, which its Python interface
# cannot write. This is KiCad's standard 1.6 mm, 2-layer stack with the colours added.
LAYER_STACK = f"""
		(stackup
			(layer "F.SilkS" (type "Top Silk Screen") (color "{layout.SILKSCREEN_COLOR}"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (color "{layout.SOLDER_MASK_COLOR}") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4")
				(epsilon_r 4.5) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (color "{layout.SOLDER_MASK_COLOR}") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen") (color "{layout.SILKSCREEN_COLOR}"))
			(copper_finish "None")
			(dielectric_constraints no)
		)"""  # noqa: E501


def mm(value):
    return pcbnew.FromMM(value)


def point(x, y):
    """Board position to KiCad sheet position."""
    left, top = layout.SHEET_ORIGIN
    return pcbnew.VECTOR2I(mm(left + x), mm(top + y))


def load_footprint(footprint_id):
    library, name = footprint_id.split(":")
    directory = Path(os.environ[FOOTPRINT_DIR_VARIABLE]) / f"{library}.pretty"
    footprint = pcbnew.FootprintLoad(str(directory), name)
    if footprint is None:
        raise ValueError(f"{footprint_id} is not in the KiCad library")
    footprint.SetFPID(pcbnew.LIB_ID(library, name))
    return footprint


class BoardWriter:
    def __init__(self, path):
        self.path = str(path)
        self.board = pcbnew.NewBoard(self.path)
        self.nets = {}

    def set_design_rules(self):
        settings = self.board.GetDesignSettings()
        settings.m_TrackMinWidth = mm(layout.MIN_TRACK)
        settings.m_MinClearance = mm(layout.MIN_CLEARANCE)
        settings.m_CopperEdgeClearance = mm(layout.MIN_EDGE_CLEARANCE)
        settings.m_ViasMinSize = mm(layout.MIN_VIA_DIAMETER)
        settings.m_MinThroughDrill = mm(layout.MIN_DRILL)
        default = settings.m_NetSettings.GetDefaultNetclass()
        default.SetClearance(mm(layout.MIN_CLEARANCE))
        default.SetTrackWidth(mm(layout.DEFAULT_TRACK))
        default.SetViaDiameter(mm(layout.VIA_DIAMETER))
        default.SetViaDrill(mm(layout.VIA_DRILL))

    def net(self, name):
        if name not in self.nets:
            self.nets[name] = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(self.nets[name])
        return self.nets[name]

    def add_part(self, part, placement):
        footprint = load_footprint(part.footprint)
        footprint.SetReference(part.ref)
        footprint.SetValue(part.value)
        self.board.Add(footprint)
        position = point(placement.x, placement.y)
        footprint.SetPosition(position)
        if placement.bottom:
            footprint.Flip(position, pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        footprint.SetOrientationDegrees(placement.rotation)
        # Ties the footprint to its schematic symbol.
        footprint.SetPath(pcbnew.KIID_PATH(f"/{stable_uuid('s' + part.ref)}"))
        symbol = load_symbol(part.symbol)
        for pad in footprint.Pads():
            number = pad.GetNumber()
            if number:  # unnumbered pads only shape the solder paste
                net = part.pins[number] or unconnected_net(part.ref, number, symbol)
                pad.SetNet(self.net(net))
        footprint.Value().SetVisible(False)
        reference = footprint.Reference()
        size = mm(layout.REFERENCE_TEXT_SIZE)
        reference.SetTextSize(pcbnew.VECTOR2I(size, size))
        reference.SetTextThickness(mm(layout.REFERENCE_TEXT_THICKNESS))
        reference.SetPosition(point(*placement.label))
        reference.SetTextAngleDegrees(0)
        reference.SetKeepUpright(True)

    def add_mounting_hole(self, ref, position):
        hole = load_footprint(layout.MOUNTING_HOLE_FOOTPRINT)
        hole.SetReference(ref)
        hole.SetValue("M2.5")
        self.board.Add(hole)
        hole.SetPosition(point(*position))
        for pad in hole.Pads():
            pad.SetLocalClearance(mm(layout.MOUNTING_HOLE_CLEARANCE))
        hole.Reference().SetVisible(False)
        hole.Value().SetVisible(False)
        hole.SetAttributes(
            pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES
        )

    def add_track(self, track):
        for start, end in zip(track.points, track.points[1:]):
            segment = pcbnew.PCB_TRACK(self.board)
            segment.SetStart(point(*start))
            segment.SetEnd(point(*end))
            segment.SetWidth(mm(track.width))
            segment.SetLayer(pcbnew.B_Cu if track.bottom else pcbnew.F_Cu)
            segment.SetNet(self.net(track.net))
            self.board.Add(segment)

    def add_via(self, net, x, y):
        via = pcbnew.PCB_VIA(self.board)
        via.SetPosition(point(x, y))
        via.SetWidth(mm(layout.VIA_DIAMETER))
        via.SetDrill(mm(layout.VIA_DRILL))
        via.SetNet(self.net(net))
        self.board.Add(via)

    def _add_outline_shape(self, shape):
        shape.SetLayer(pcbnew.Edge_Cuts)
        shape.SetWidth(mm(OUTLINE_WIDTH))
        self.board.Add(shape)

    def add_line(self, start, end):
        shape = pcbnew.PCB_SHAPE(self.board, pcbnew.SHAPE_T_SEGMENT)
        shape.SetStart(point(*start))
        shape.SetEnd(point(*end))
        self._add_outline_shape(shape)

    def add_arc(self, start, middle, end):
        shape = pcbnew.PCB_SHAPE(self.board, pcbnew.SHAPE_T_ARC)
        shape.SetArcGeometry(point(*start), point(*middle), point(*end))
        self._add_outline_shape(shape)

    def add_outline(self):
        width, height = layout.BOARD_WIDTH, layout.BOARD_HEIGHT
        corners = ((0, 0), (width, 0), (width, height), (0, height))
        for start, end in zip(corners, corners[1:] + corners[:1]):
            self.add_line(start, end)

    def add_slot(self):
        half = layout.SLOT_WIDTH / 2
        left, right = layout.SLOT_X - half, layout.SLOT_X + half
        top, bottom = layout.SLOT_TOP, layout.SLOT_BOTTOM
        self.add_line((left, top), (left, bottom))
        self.add_line((right, top), (right, bottom))
        self.add_arc((left, top), (layout.SLOT_X, top - half), (right, top))
        self.add_arc((right, bottom), (layout.SLOT_X, bottom + half), (left, bottom))

    def add_label(self, label):
        text = pcbnew.PCB_TEXT(self.board)
        text.SetText(label.text)
        text.SetPosition(point(label.x, label.y))
        text.SetTextSize(pcbnew.VECTOR2I(mm(label.size), mm(label.size)))
        text.SetTextThickness(mm(max(MIN_TEXT_THICKNESS, label.size * 0.15)))
        text.SetLayer(pcbnew.B_SilkS if label.bottom else pcbnew.F_SilkS)
        text.SetMirrored(label.bottom)
        if label.align_left:
            text.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        self.board.Add(text)

    def add_artwork(self, artwork):
        shapes, holes = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
        for target, outlines in zip((shapes, holes), polygons(artwork)):
            for outline in outlines:
                target.NewOutline()
                for corner in outline:
                    position = point(*corner)
                    target.Append(position.x, position.y)
        shapes.BooleanSubtract(holes)
        shapes.Fracture()  # KiCad's file format has no holes, so join them to the edge
        for index in range(shapes.OutlineCount()):
            shape = pcbnew.PCB_SHAPE(self.board, pcbnew.SHAPE_T_POLY)
            shape.SetPolyShape(pcbnew.SHAPE_POLY_SET(shapes.Outline(index)))
            shape.SetFilled(True)
            shape.SetWidth(0)
            shape.SetLayer(pcbnew.F_SilkS)
            self.board.Add(shape)

    def add_flight_track(self):
        start, end, width = layout.TRACK_LINE
        line = pcbnew.PCB_SHAPE(self.board, pcbnew.SHAPE_T_SEGMENT)
        line.SetStart(point(start, layout.TRACK_Y))
        line.SetEnd(point(end, layout.TRACK_Y))
        line.SetWidth(mm(width))
        line.SetLayer(pcbnew.F_SilkS)
        self.board.Add(line)
        for x, radius in layout.TRACK_DOTS:
            dot = pcbnew.PCB_SHAPE(self.board, pcbnew.SHAPE_T_CIRCLE)
            dot.SetCenter(point(x, layout.TRACK_Y))
            dot.SetEnd(point(x + radius, layout.TRACK_Y))
            dot.SetFilled(True)
            dot.SetWidth(0)
            dot.SetLayer(pcbnew.F_SilkS)
            self.board.Add(dot)

    def add_ground_area(self, layer, left):
        margin = layout.ZONE_MARGIN
        right, bottom = layout.BOARD_WIDTH - margin, layout.BOARD_HEIGHT - margin
        zone = pcbnew.ZONE(self.board)
        zone.SetLayer(layer)
        zone.SetNet(self.net(layout.GND))
        outline = zone.Outline()
        outline.NewOutline()
        for corner in ((left, margin), (right, margin), (right, bottom), (left, bottom)):
            position = point(*corner)
            outline.Append(position.x, position.y)
        zone.SetLocalClearance(mm(layout.ZONE_CLEARANCE))
        zone.SetMinThickness(mm(layout.ZONE_MIN_WIDTH))
        zone.SetThermalReliefGap(mm(layout.THERMAL_GAP))
        zone.SetThermalReliefSpokeWidth(mm(layout.THERMAL_SPOKE))
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        self.board.Add(zone)

    def save(self, revision):
        self.board.BuildConnectivity()
        pcbnew.ZONE_FILLER(self.board).Fill(self.board.Zones())
        title_block = self.board.GetTitleBlock()
        title_block.SetTitle(layout.TITLE)
        title_block.SetRevision(revision)
        pcbnew.SaveBoard(self.path, self.board)
        self._write_layer_stack()

    def _write_layer_stack(self):
        path = Path(self.path)
        before, setup, after = path.read_text().partition("(setup")
        path.write_text(before + setup + LAYER_STACK + after)
        # Load and save once more, so KiCad checks the text and formats it.
        pcbnew.SaveBoard(self.path, pcbnew.LoadBoard(self.path))


def write_board(revision, parts, path):
    writer = BoardWriter(path)
    writer.set_design_rules()
    for ref, placement in layout.PLACEMENTS.items():
        writer.add_part(parts[ref], placement)
    for track in layout.TRACKS:
        writer.add_track(track)
    for via in layout.VIAS:
        writer.add_via(*via)
    writer.add_outline()
    writer.add_slot()
    for ref, position in layout.MOUNTING_HOLES.items():
        writer.add_mounting_hole(ref, position)
    for label in layout.LABELS:
        writer.add_label(label)
    for artwork in layout.ARTWORK:
        writer.add_artwork(artwork)
    writer.add_flight_track()
    writer.add_ground_area(pcbnew.B_Cu, layout.ZONE_MARGIN)
    writer.add_ground_area(pcbnew.F_Cu, layout.TOP_ZONE_LEFT)
    writer.save(revision)
