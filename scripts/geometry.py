"""The shapes a layout is made of. Positions are millimetres, seen from the top."""

from dataclasses import dataclass

GND = "GND"


@dataclass(frozen=True)
class Placement:
    x: float
    y: float
    rotation: float
    label: tuple | None  # position of the reference text, or None to leave it off the print


@dataclass(frozen=True)
class Track:
    net: str
    points: tuple
    width: float = 0.25
    bottom: bool = False


@dataclass(frozen=True)
class Artwork:
    """A vector drawing from hardware/, printed on the top and placed by its centre."""

    file: str
    x: float
    y: float
    width: float
    rotation: float = 0
