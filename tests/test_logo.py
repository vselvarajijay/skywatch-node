import layout
import pytest
from logo import logo, outlines


def test_curves_and_lines():
    assert outlines("M0 0H10V10L0 10Z") == [[(0, 0), (10, 0), (10, 10), (0, 10)]]
    curve = outlines("M0 0Q5 10 10 0Z")[0]
    assert curve[4] == (5, 5)  # the middle of the curve


def test_unknown_commands_are_an_error():
    with pytest.raises(KeyError):
        outlines("M0 0C1 1 2 2 3 3Z")


def test_logo_has_eight_letters_and_the_hole_in_the_a():
    letters, holes = logo(*layout.LOGO)
    assert len(letters) == 8
    assert len(holes) == 1


def test_logo_fits_where_it_was_placed():
    centre_x, _, width = layout.LOGO
    xs = [x for letter in logo(*layout.LOGO)[0] for x, _ in letter]
    assert min(xs) == pytest.approx(centre_x - width / 2, abs=0.01)
    assert max(xs) == pytest.approx(centre_x + width / 2, abs=0.01)
    assert max(xs) < layout.BOARD_WIDTH - layout.MIN_EDGE_CLEARANCE
