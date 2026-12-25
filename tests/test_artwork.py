import layout
import pytest
from artwork import outlines, polygons

LOGO = next(art for art in layout.ARTWORK if art.file == "skywatch-logo.svg")


def test_curves_and_lines():
    assert outlines("M0 0H10V10L0 10Z") == [[(0, 0), (10, 0), (10, 10), (0, 10)]]
    assert outlines("M0 0Q5 10 10 0Z")[0][4] == (5, 5)  # the middle of the curve
    assert outlines("M0 0C0 4 8 4 8 0Z")[0][4] == (4, 3)


def test_unknown_commands_are_an_error():
    with pytest.raises(KeyError):
        outlines("M0 0c1 1 2 2 3 3Z")


def test_logo_has_eight_letters_and_the_hole_in_the_a():
    letters, holes = polygons(LOGO)
    assert (len(letters), len(holes)) == (8, 1)


@pytest.mark.parametrize("art", layout.ARTWORK)
def test_artwork_is_on_the_board(art):
    corners = [corner for shape in polygons(art)[0] for corner in shape]
    assert min(x for x, _ in corners) > layout.MIN_EDGE_CLEARANCE
    assert max(x for x, _ in corners) < layout.BOARD_WIDTH - layout.MIN_EDGE_CLEARANCE
    assert max(y for _, y in corners) < layout.BOARD_BOTTOM - layout.MIN_EDGE_CLEARANCE
