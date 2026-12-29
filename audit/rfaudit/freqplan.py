"""Which harmonics and mixing products of the board's own signals land in a receive band?"""

import re
from math import ceil, floor

from .common import Result

# MHz. Aircraft bands are the signals' own widths, not the wider filter passbands.
RECEIVE = {
    "airband_voice": (118, 137),
    "airband_if": (21.3925, 21.4075),
    "uat_978": (977.35, 978.65),
    "adsb_1090": (1089, 1091),
    "c5_ble": (2402, 2480),
    "c5_wifi_2g4": (2402, 2472),
    "c5_wifi_ch44": (5210, 5230),
    "c5_wifi_ch149": (5735, 5755),
}
# name: (lowest, highest) fundamental in MHz, highest harmonic checked
SOURCES = {
    "phone_link": (2402, 2480, 5),
    "lo": (139.4, 158.4, 40),
    "s3_crystal": (40, 40, 144),
    "c5_crystal": (48, 48, 120),
    "m1421_crystal": (48, 48, 120),
    "crystal_27mhz": (27, 27, 213),
    "i2s_bit_clock": (3.072, 3.072, 360),
    "usb": (12, 12, 100),
    "flash_80mhz": (80, 80, 72),
    "s3_cpu": (160, 160, 36),
    "c5_cpu": (240, 240, 24),
    "buck": (1.5, 1.5, 740),
}


def sources(geometry):
    """SOURCES, with the crystal's frequency read from the board."""
    value = geometry["parts"]["Y1"][3]
    found = re.match(r"([\d.]+)\s*MHz", value)
    if not found:
        raise ValueError(f"Y1 has no frequency in its value: {value}")
    mhz = float(found[1])
    return SOURCES | {"crystal_27mhz": (mhz, mhz, SOURCES["crystal_27mhz"][2])}


def harmonics(low, high, band, most):
    """Harmonic numbers of a source tuned anywhere in low..high that can fall in the band."""
    first, last = max(1, ceil(band[0] / high - 1e-9)), min(most, floor(band[1] / low + 1e-9))
    return [n for n in range(first, last + 1) if n * low <= band[1] and n * high >= band[0]]


def products(a, b, band):
    """IM2 and IM3 orders (m, n) of m*a + n*b that can fall in the band. a, b are (low, high)."""
    found = []
    for m, n in ((1, 1), (1, -1), (-1, 1), (2, 1), (2, -1), (-2, 1), (1, 2), (1, -2), (-1, 2)):
        ends = [m * x + n * y for x in a for y in b]
        if min(ends) <= band[1] and max(ends) >= band[0]:
            found.append((m, n))
    return found


def check(sources=SOURCES, bands=RECEIVE):
    """Hits are listed here. Whether one matters is decided by its level, in coexist.py."""
    results = []
    for name, (low, high, most) in sources.items():
        for victim, band in bands.items():
            orders = harmonics(low, high, band, most)
            if name == "phone_link" and victim in ("c5_ble", "c5_wifi_2g4"):
                text = "The C5 sends to phones in the same band it listens to, so it takes turns"
            elif orders:
                n = orders[0]
                spot = f"{n * low:.3f}" if low == high else f"{n} x {low}-{high}"
                more = f" and {len(orders) - 1} more" if len(orders) > 1 else ""
                text = f"{name} harmonic {n} ({spot} MHz){more} lands in {victim}"
            else:
                continue
            data = {"source": name, "victim": victim, "orders": orders}
            key = f"frequency/{name}/{victim}"
            results.append(Result(key, "frequency plan", "INFO", "CALCULATED", text, data=data))
    names = list(sources)
    for i, one in enumerate(names):
        for two in names[i + 1 :]:
            for victim, band in bands.items():
                if victim == "airband_if":
                    continue
                orders = products(sources[one][:2], sources[two][:2], band)
                if orders:
                    text = f"{one} and {two} mix into {victim}: " + ", ".join(
                        f"{m:+d} x {one} {n:+d} x {two}" for m, n in orders
                    )
                    data = {"source": f"{one}+{two}", "victim": victim, "orders": orders}
                    key = f"frequency/{one}+{two}/{victim}"
                    results.append(
                        Result(key, "frequency plan", "INFO", "CALCULATED", text, data=data)
                    )
    return results
