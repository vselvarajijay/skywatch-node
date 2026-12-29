"""Every transmitter and noise source against every receiver, in dB of margin.

margin = allowed at the receiver - (source level + coupling - filter rejection)
Noise, blocking, desense, intermodulation and safe input are separate checks.
"""

import json
from itertools import combinations
from math import hypot, log10, pi

from . import freqplan
from .common import AUDIT, Result, db, judge, undb

KTB = -173.8  # dBm/Hz at 300 K
C = 299.792458  # m times MHz
PLACE = {  # part that stands for each clock or regulator
    "lo": "U8",
    "s3_crystal": "U40",
    "c5_crystal": "U41",
    "m1421_crystal": "U24",
    "crystal_27mhz": "Y1",
    "i2s_bit_clock": "U7",
    "usb": "U20",
    "flash_80mhz": "U40",
    "s3_cpu": "U40",
    "c5_cpu": "U41",
    "buck": "U43",
}
LINK = "phone_link"  # the board's only transmitter
LINK_MHZ = (2402, 2440, 2480)  # where the antennas are simulated
BANDS = {"c5_wifi_ch44": "c5_wifi_5g", "c5_wifi_ch149": "c5_wifi_5g"}


def free_space(mhz, metres):
    """Path gain between isotropic antennas, in dB."""
    return -20 * log10(4 * pi * metres * mhz / C)


def allowed_db(desense):
    """Interference to noise ratio that raises the noise floor by `desense` dB."""
    return 10 * log10(10 ** (desense / 10) - 1)


def receiver_noise(r):
    """Noise power in the receiver's bandwidth at its connector, in dBm."""
    if "noise_figure_db" in r:
        return KTB + db(r["bandwidth_hz"]) + r["noise_figure_db"]
    noise = r["sensitivity_dbm"] - r["snr_db"]
    if "gain_db" not in r:
        return noise
    front = KTB + db(r["bandwidth_hz"]) + r["front_noise_figure_db"]
    return db(undb(noise - r["gain_db"]) + undb(front))


def im3(two, one, ip3):
    """Input-referred level of 2*f_two - f_one."""
    return 2 * two + one - 2 * ip3


def wave_level(mhz, fundamental, volts, edge_ns):
    """Power in dBm that a harmonic of a trapezoid wave gives 50 ohm, from its envelope."""
    order = mhz / fundamental
    peak = 2 * volts / pi / order * min(1, 1 / (pi * mhz * 1e6 * edge_ns * 1e-9))
    return db(peak**2 / (8 * 50) * 1000)


class Model:
    """Cached simulations are {"structure": hash, "paths": {"U40-antenna>J4": [[MHz, dB]]}}.

    `coupling` is antenna to antenna, `noise` is trace to antenna. `layout` and `copper` are the
    hashes they need to carry for this board.
    """

    def __init__(
        self, geometry, model, limits, coupling=None, layout=None, noise=None, copper=None
    ):
        self.g, self.m, self.limits = geometry, model, limits["coexistence"]
        self.coupling, self.layout = coupling, layout
        self.noise_paths, self.noise_stale = {}, False
        if noise:
            self.noise_paths, self.noise_stale = noise["paths"], noise["structure"] != copper
        self.noise = {k: receiver_noise(r) for k, r in model["receivers"].items()}
        self.total = {k: [] for k in self.noise}  # (source, conservative, best) in dBm
        self.results = []
        self.sources = freqplan.sources(geometry)

    @property
    def stale(self):
        return bool(self.coupling) and self.coupling.get("structure") != self.layout

    def distance(self, part, connector):
        if part == "U40-antenna":
            x, y = self.g["parts"]["U40"][0], 184
        else:
            x, y = self.g["parts"][part][:2]
        cx, cy = self.g["parts"][connector][:2]
        return hypot(x - cx, y - cy) / 1000

    def path(self, part, connector, mhz):
        """(conservative dB, best dB, label). Simulated if a result covers this frequency."""
        points = (self.coupling or {}).get("paths", {}).get(f"{part}>{connector}", [])
        if points and points[0][0] <= mhz <= points[-1][0]:
            for (f1, a), (f2, b) in zip(points, points[1:]):
                if f1 <= mhz <= f2 and f2 < 1.2 * f1:  # never across a gap between two bands
                    value = a + (b - a) * (mhz - f1) / (f2 - f1)
                    error = self.m["simulated_coupling_error_db"]
                    return value + error["assume"], value + error["best"], "SIMULATED"
        gain, error = self.m["antenna_gain_dbi"], self.m["coupling_estimate_error_db"]
        ends = 2 if part in ("U40-antenna", "J4") else 1  # an EIRP already includes its own antenna
        loss, top = free_space(mhz, self.distance(part, connector)), self.m["max_coupling_db"]
        high = min(top, loss + ends * gain["assume"] + error["assume"])
        return high, min(top, loss + ends * gain["best"] + error["best"]), "ASSUMED"

    def link(self, connector):
        """path() from the phone link's antenna, at the worst frequency it uses."""
        band = freqplan.SOURCES[LINK][:2]
        points = [p for p in LINK_MHZ if band[0] <= p <= band[1]]
        found = [self.path(self.m["phone_link"]["connector"], connector, mhz) for mhz in points]
        return max(p[0] for p in found), max(p[1] for p in found), found[0][2]

    def front_filter(self, sender, connector):
        """(conservative, best) rejection ahead of the aircraft amplifier, none if not fitted."""
        filt = self.m["front_filter"]
        if connector != "J3" or filt["part"] not in self.g["parts"]:
            return 0, 0
        return tuple(filt["rejection_db"][sender][k] for k in ("assume", "best"))

    def trace_gain(self, source, connector, mhz):
        """Simulated gain from a 50 ohm driver on the source's trace to an antenna, or None."""
        for (f1, a), (f2, b) in zip(
            *(self.noise_paths.get(f"{source}>{connector}", [])[k:] for k in (0, 1))
        ):
            if f1 <= mhz <= f2 and f2 < 1.2 * f1:
                return max(a, b)
        return None

    def add(self, kind, source, victim, margin, best, label, text, **data):
        status = "STALE" if self.stale and label == "SIMULATED" else None
        # Simulated coupling uses assumed antennas too, so a pair never gets better than ASSUMED.
        status = status or judge(margin, best, assumed=True)
        data |= {"source": source, "victim": victim, "best_margin": round(best, 2)}
        self.results.append(
            Result(
                f"coexistence/{kind}/{source}/{victim}",
                kind,
                status,
                label,
                text,
                margin,
                data=data,
            )
        )

    def in_band(self, source, victim, level, best, label, text, kind="in-band noise"):
        limit = self.limits["in_band_noise_to_receiver_noise_db"]["max"]
        allowed = self.noise[victim] + limit
        self.total[victim].append((source, level, best))
        text += f": {level:.1f} dBm at the connector, {allowed:.1f} allowed"
        self.add(kind, source, victim, allowed - level, allowed - best, label, text)

    def transmitter(self):
        m, limits = self.m, self.limits
        link = m["phone_link"]
        power, home = link["transmit_dbm"]["normal"], link["connector"]
        for victim, r in m["receivers"].items():
            con = r["connector"]
            if con == home:
                continue  # the same radio, see time_sharing
            noise, width = link["broadband_noise_dbm_hz"][victim], db(r["bandwidth_hz"])
            high, low, kind = self.path(home, con, r["mhz"])
            # The assumed level is an EIRP, so the antenna's own gain is not added again.
            gain = m["antenna_gain_dbi"] if kind == "ASSUMED" else {"assume": 0, "best": 0}
            self.in_band(
                f"{LINK}_noise",
                victim,
                noise["assume"] + width + high - (gain["assume"] if high < 0 else 0),
                noise["best"] + width + low - gain["best"],
                "ASSUMED",
                "Phone link broadband noise, level unknown",
            )
            limit, need = m["blocking_dbm"][victim], limits["blocking_margin_db"]["min"]
            high, low, label = self.link(con)
            weak, strong = self.front_filter(LINK, con)
            label = "ASSUMED" if limit["assume"] != limit["best"] else label
            at, where = power + high - weak, "U46" if con == "J3" else con
            self.add(
                "blocking",
                LINK,
                victim,
                limit["assume"] - at - need,
                limit["best"] - (power + low - strong) - need,
                label,
                f"Phone link at {power} dBm: {at:.1f} dBm at {where}, "
                f"{limit['assume']} tolerated, {need} dB margin required",
            )
        self.safe_input()
        self.time_sharing()

    def time_sharing(self):
        """Nothing here can show how many drone messages one radio misses while it serves phones."""
        text = (
            "The C5 takes turns between phones and Remote ID on one radio. Espressif rates Wi-Fi "
            "listening with Bluetooth as supported but unstable. Missed messages were not measured"
        )
        self.results.append(
            Result(
                f"coexistence/time sharing/{LINK}/c5_remote_id",
                "time sharing",
                "UNPROVEN",
                "ASSUMED",
                text,
            )
        )

    def safe_input(self):
        m, need = self.m, self.limits["max_safe_input_margin_db"]["min"]
        power, chain = m["phone_link"]["transmit_dbm"]["damage_case"], m["aircraft_chain_2g4"]
        gain = chain["amplifier_gain_db"] - chain["splitter_loss_db"]
        for name, limit in m["max_input_dbm"].items():
            con = {"ad": "J3", "ua": "J3", "ai": "J2"}[name[:2]]
            high, low, label = self.link(con)
            weak, strong = self.front_filter(LINK, con)
            high, low = high - weak, low - strong
            if name.endswith("_module"):
                part = "FL2" if name.startswith("adsb") else "FL3"
                saw = chain["saw_rejection_db"][part]
                fitted = part in self.g["parts"]
                high += gain - (saw["assume"] if fitted else 0)
                low += gain - (saw["best"] if fitted else 0)
                label = "ASSUMED"
            self.add(
                "max safe input",
                LINK,
                name,
                limit["assume"] - power - high - need,
                limit["best"] - power - low - need,
                label,
                f"C5 at its {power} dBm maximum: {power + high:.1f} dBm, "
                f"limit {limit['assume']} dBm, {need} dB margin required",
            )

    def clocks(self):
        levels = self.m["unknown_emission_eirp_dbm"]
        for source, part in PLACE.items():
            low, high, most = self.sources[source]
            for band, limits in freqplan.RECEIVE.items():
                victim = BANDS.get(band, band)
                orders = freqplan.harmonics(low, high, limits, most)
                if victim not in self.noise or not orders:
                    continue
                r = self.m["receivers"][victim]
                mhz = min(max(orders[0] * low, limits[0]), limits[1])
                key = "below_216_mhz" if mhz < 216 else "from_216_to_960_mhz"
                key = "above_960_mhz" if mhz >= 960 else key
                near, far, _ = self.path(part, r["connector"], mhz)
                name = source if victim == band else f"{source}@{band[8:]}"
                text = f"{source} harmonic {orders[0]} near {mhz:.1f} MHz"
                level = levels[key] + near, levels[key] - levels["best_db_below"] + far
                basis = "level unknown"
                gain = self.trace_gain(source, r["connector"], mhz)
                if gain is not None:
                    wave, error = (
                        self.m["trace_waves"][source],
                        self.m["trace_coupling_error_db"],
                    )
                    level = tuple(
                        wave_level(orders[0] * low, low, wave["volts"], wave["edge_ns"][k])
                        + gain
                        + error[k]
                        - (wave.get("best_credit_db", 0) if k == "best" else 0)
                        for k in ("assume", "best")
                    )
                    basis = "simulated trace to antenna coupling, assumed waveform"
                self.in_band(name, victim, *level, "ASSUMED", f"{text}, {basis}")
                if gain is not None and self.noise_stale:
                    self.results[-1].status = "STALE"

    def intermod(self):
        """2 x phone - phone link, made in the aircraft amplifier, which has no band filter."""
        phone, ip3 = self.m["phone"], self.m["shared_amplifier_input_ip3_dbm"]["value"]
        link = freqplan.SOURCES[LINK][:2]
        high, low, _ = self.link("J3")
        weak, strong = self.front_filter(LINK, "J3")
        high, low = high - weak, low - strong
        for victim in ("uat_978", "adsb_1090"):
            for band, uplink in phone["uplink_mhz"].items():
                hits = freqplan.products(uplink, link, freqplan.RECEIVE[victim])
                if (2, -1) not in hits:
                    continue
                mhz, gain = sum(uplink) / 2, self.m["antenna_gain_dbi"]
                stop = dict(zip(("assume", "best"), self.front_filter(band, "J3"), strict=True))
                levels = [
                    im3(
                        phone["power_dbm"]
                        + free_space(mhz, phone["distance_m"][k])
                        + gain[k]
                        - stop[k],
                        self.m["phone_link"]["transmit_dbm"]["normal"] + path,
                        ip3,
                    )
                    for k, path in (("assume", high), ("best", low))
                ]
                text = f"2 x phone ({band}) - phone link, made in U46"
                self.in_band(
                    f"{LINK}+{band}", victim, *levels, "ASSUMED", text, kind="intermodulation"
                )
                self.total[victim].pop()  # needs a phone, so it is not part of the board's own sum

    def desense(self):
        most = self.limits["desense_total_db"]["max"]
        for victim, parts in self.total.items():
            if not parts:
                continue

            def rise(k, noise=self.noise[victim], parts=parts):
                return db(1 + sum(undb(p[k] - noise) for p in parts))

            worst = max(parts, key=lambda p: p[1])[0]
            text = f"All board sources together: {rise(1):.1f} dB, or {rise(2):.2f} dB at best"
            self.add(
                "desense",
                "everything",
                victim,
                most - rise(1),
                most - rise(2),
                "ASSUMED",
                f"{text}. At most {most} dB. Largest: {worst}",
            )

    def filters(self):
        pads = {}
        for _, net, name, _, _ in self.g["pads"]:
            pads.setdefault(name.split(".")[0], set()).add(net)
        for part, nets in self.m["filters"].items():
            missing = [n for n in nets if n not in pads.get(part, ())]
            text = f"{part} sits between {' and '.join(nets)}"
            if missing:
                text = f"{part} is missing or not connected to {', '.join(missing)}"
            self.results.append(
                Result(
                    f"coexistence/filter/{part}",
                    "filters",
                    "FAIL" if missing else "PASS",
                    "MEASURED FROM LAYOUT",
                    text,
                )
            )

    def run(self):
        self.filters()
        self.transmitter()
        self.clocks()
        self.intermod()
        self.desense()
        if self.coupling is None or self.stale:
            status = "STALE" if self.stale else "NOT RUN"
            text = "Antenna coupling simulation " + (
                "was made for another layout" if self.stale else "has no result for this layout"
            )
            self.results.append(
                Result("coexistence/coupling", "coupling", status, "SIMULATED", text)
            )
        return self.results


def combinations_of(model):
    """Desense of each receiver for every set of board sources that can be on together."""
    rows = []
    for victim, parts in model.total.items():
        for count in range(1, len(parts) + 1):
            for chosen in combinations(parts, count):
                rise = db(1 + sum(undb(p[1] - model.noise[victim]) for p in chosen))
                rows.append((victim, [p[0] for p in chosen], rise))
    return rows


def matrix(results):
    """{source: {victim: worst result}} over the pair checks."""
    cells = {}
    for r in results:
        if {"source", "victim"} <= r.data.keys() and r.margin is not None:
            row = cells.setdefault(r.data["source"], {})
            victim = r.data["victim"]
            if victim not in row or r.margin < row[victim].margin:
                row[victim] = r
    return cells


COUPLING = AUDIT / "results/coupling.json"
NOISE = AUDIT / "results/noise.json"


def cached_model(geometry, limits, model, structure_hash):
    """The model with whatever coupling was simulated for this board."""
    caches = [json.loads(p.read_text()) if p.exists() else None for p in (COUPLING, NOISE)]
    hashes = [structure_hash(geometry, n) for n in ("antennas", "all_copper")]
    found = Model(geometry, model, limits, caches[0], hashes[0], caches[1], hashes[1])
    found.run()
    return found
