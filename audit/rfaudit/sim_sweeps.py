"""Board tolerance sweep of the feeds, and every set of sources that can be on together."""

import json
from itertools import product

import numpy as np

from .coexist import LINK, cached_model, combinations_of, free_space, im3
from .common import ROOT, Result, db, judge, load, save, undb
from .layout_rules import FEEDS, Copper, side_gap, structure_hash, track_impedance
from .layout_rules import samples as walk
from .run import structure

# ASSUMED fabrication spread. The fabricator has confirmed none of it.
SPREAD = {"height": 0.10, "dk": 0.05, "width_mm": 0.025, "copper": 0.20}


def main():
    geometry = json.loads((ROOT / "build/audit/geometry.json").read_text())
    limits, model = load("limits.yaml"), load("model.yaml")
    copper, results = Copper(geometry), []
    height, dk, _, thick = copper.dielectric()
    rule = limits["rf_layout"]["feed_impedance_with_tolerance_ohm"]
    for net in FEEDS:
        ground = copper.ground("F.Cu")
        gaps = [(w, min(side_gap(ground, p, d, w), 1.5)) for p, d, w in walk(copper, net, 0.5)]
        width, gap = np.median(gaps, axis=0)
        corners = [
            track_impedance(
                width + a * SPREAD["width_mm"], gap - a * SPREAD["width_mm"] / 2,
                height * (1 + b * SPREAD["height"]), dk * (1 + c * SPREAD["dk"]),
                thick * (1 + d * SPREAD["copper"]),
            )
            for a, b, c, d in product((-1, 1), repeat=4)
        ]  # fmt: skip
        margin = min(min(corners) - rule["min"], rule["max"] - max(corners))
        text = f"{net}: {min(corners):.1f} to {max(corners):.1f} ohm over fabrication corners"
        results.append(
            Result(f"sweeps/impedance/{net}", "sweeps", judge(margin, 1, True), "CALCULATED", text,
                   margin, "ohm", SPREAD)
        )  # fmt: skip

    found = cached_model(geometry, limits, model, structure_hash)
    rows = combinations_of(found)
    most = limits["coexistence"]["desense_total_db"]["max"]
    for victim in found.noise:
        mine = [r for r in rows if r[0] == victim]
        if not mine:
            continue
        fine = [r for r in mine if r[2] <= most]
        single = sorted((r for r in mine if len(r[1]) == 1), key=lambda r: -r[2])
        text = f"{victim}: {len(fine)} of {len(mine)} combinations stay within {most} dB. Alone: "
        text += ", ".join(f"{r[1][0]} {r[2]:.0f} dB" for r in single[:4])
        worst = max(r[2] for r in mine)
        status, name = judge(most - worst, 1, True), f"sweeps/combinations/{victim}"
        results.append(Result(name, "sweeps", status, "ASSUMED", text, most - worst))
    # Desense by the phone and S3 together, over the phone's distance
    phone, ip3 = model["phone"], model["shared_amplifier_input_ip3_dbm"]["value"]
    link = model["phone_link"]["transmit_dbm"]["normal"] + found.link("J3")[0]
    link -= found.front_filter(LINK, "J3")[0]
    for victim, mhz in (("uat_978", 1700), ("adsb_1090", 1760)):

        def rise(metres, victim=victim, mhz=mhz):
            level = (
                phone["power_dbm"]
                + free_space(mhz, metres)
                + model["antenna_gain_dbi"]["assume"]
                - found.front_filter("lte_3", "J3")[0]
            )
            return db(1 + undb(im3(level, link, ip3) - found.noise[victim]))

        safe = next((m for m in np.arange(0.5, 1000, 0.5) if rise(m) <= most), None)
        text = (
            f"{victim}: a phone at {phone['power_dbm']} dBm on LTE band 3 or 66 has to be {safe} m "
            f"away while the phone link transmits, or mixing in U46 costs over {most} dB. "
            f"At 1 m it costs {rise(1):.0f} dB"
        )
        results.append(
            # Not a margin: a shorter distance is better. The intermodulation rows have the margin.
            Result(f"sweeps/phone/{victim}", "sweeps", "INFO", "ASSUMED", text)
        )
    # How close other people's transmitters may come before an input could be damaged
    need = limits["coexistence"]["max_safe_input_margin_db"]["min"]
    for name, t in model["external_transmitters"].items():
        most = model["max_input_dbm"][t["victim"]]["assume"] - need
        gain = model["antenna_gain_dbi"]["assume"]
        near = 10 ** ((t["eirp_dbm"] + gain + free_space(t["mhz"], 1) - most) / 20)
        text = f"{name}, {t['eirp_dbm']} dBm at {t['mhz']} MHz: stays under {most} dBm at the "
        text += f"{t['victim']} input beyond {near:.1f} m, in free space"
        results.append(
            Result(f"sweeps/external/{name}", "sweeps", "INFO", "ASSUMED", text, near, "m")
        )
    save("sweeps", structure(geometry, "model"), results)


if __name__ == "__main__":
    main()
