"""The arithmetic, against answers worked out by hand."""

import copy
import json
import shutil
from datetime import date

import pytest
from rfaudit import coexist, firmware, freqplan
from rfaudit.common import AUDIT, Result, apply_waivers, judge, load, method
from rfaudit.run import (
    SIMULATIONS,
    cached,
    changed_rules,
    new_failures,
    regressions,
    renamed,
    resolved,
    solver_checks,
    solver_methods,
    structure,
)


def row(name="a", status="FAIL", margin=-1.0):
    return Result(name, "g", status, "CALCULATED", "text", margin)


def test_free_space_loss():
    assert coexist.free_space(2440, 1) == pytest.approx(-40.2, abs=0.05)
    assert coexist.free_space(1090, 100) == pytest.approx(-73.2, abs=0.05)


def test_one_db_desense_is_minus_5_9_db():
    assert coexist.allowed_db(1) == pytest.approx(-5.87, abs=0.01)


def test_limit_in_file_matches_one_db_desense(limits):
    limit = limits["coexistence"]["in_band_noise_to_receiver_noise_db"]["max"]
    assert limit <= coexist.allowed_db(limits["coexistence"]["desense_total_db"]["max"]) + 0.03


def test_third_order_product():
    # Two -20 dBm tones in an amplifier with +10 dBm input IP3 give -80 dBm.
    assert coexist.im3(-20, -20, 10) == -80


def test_receiver_noise(model):
    r = model["receivers"]
    assert coexist.receiver_noise(r["c5_ble"]) == pytest.approx(-106.5)
    # 10*log10(15 kHz) = 41.76
    assert coexist.receiver_noise(r["airband_voice"]) == pytest.approx(-127.95, abs=0.01)


def test_harmonics():
    assert freqplan.harmonics(40, 40, (118, 137), 10) == [3]
    assert freqplan.harmonics(2402, 2480, (5735, 5755), 5) == []
    assert freqplan.harmonics(139.4, 158.4, (1089, 1091), 40) == [7]
    assert freqplan.harmonics(12, 12, (118, 137), 100) == [10, 11]


def test_phone_and_bluetooth_mix_into_aircraft_band():
    # 2 x 1746 - 2402 = 1090
    assert (2, -1) in freqplan.products((1746, 1746), (2402, 2402), (1089, 1091))
    assert freqplan.products((824, 849), (12, 12), (1089, 1091)) == []


def test_unknown_inputs_never_pass():
    assert judge(3) == "PASS"
    assert judge(3, assumed=True) == "ASSUMED"
    assert judge(-3, best=1, assumed=True) == "UNPROVEN"
    assert judge(-3, best=-1, assumed=True) == "FAIL"
    assert judge(-3) == "FAIL"


def test_waivers():
    today = date(2026, 12, 28)
    good = {"id": "a", "reason": "r", "owner": "o", "expires": date(2027, 1, 1)}
    results = [row()]
    assert apply_waivers(results, [good], today) == [] and results[0].waived
    for change in ({"expires": date(2026, 12, 27)}, {"owner": ""}, {"id": "nothing"}):
        results = [row()]
        assert apply_waivers(results, [good | change], today) and not results[0].waived
    for status in ("STALE", "NOT RUN"):
        results = [row(status=status)]
        assert apply_waivers(results, [good], today) and not results[0].waived


def test_repository_waivers_are_valid():
    waivers = load("waivers.yaml")["waivers"]
    assert apply_waivers([row(w["id"]) for w in waivers], waivers) == []


def test_regressions():
    old = [row("a", margin=5).__dict__, row("gone", margin=1).__dict__]
    worse, gone, new = regressions([row("a", margin=4.4), row("new")], old, 0.5)
    assert (worse, gone, new) == ([("a", 5, 4.4)], ["gone"], ["new"])
    assert not regressions([row("a", margin=4.6)], old[:1], 0.5)[0]


def test_only_new_or_worse_failures_count_against_a_change():
    def left(now, before, **more):
        old = [] if before is None else [row("a", status=before).__dict__ | more]
        return [r.id for r in new_failures([row("a", status=now)], old)]

    assert left("FAIL", "FAIL") == left("UNPROVEN", "UNPROVEN") == left("UNPROVEN", "FAIL") == []
    assert left("PASS", None) == left("ASSUMED", "PASS") == []
    for before in ("PASS", "ASSUMED", "UNPROVEN", "STALE", "NOT RUN", None):
        assert left("FAIL", before) == ["a"]
    for now in ("STALE", "NOT RUN"):
        assert left(now, now) == left(now, "FAIL") == ["a"]
    assert left("FAIL", "FAIL", waived="accepted until yesterday") == ["a"]


def test_resolved_baseline_counts_only_for_its_board_and_methods(tmp_path):
    """Otherwise a solver change could hide a layout that got worse."""
    old, again = [row("a", margin=1).__dict__], [row("a", margin=2).__dict__]
    board, stored = tmp_path / "geometry.json", tmp_path / "baseline.json"
    board.write_text(json.dumps({"board_sha256": "this"}))

    def used(**change):
        good = {"board_sha256": "this", "methods": solver_methods(), "results": again}
        stored.write_text(json.dumps(good | change))
        return resolved(old, board, stored)[0]

    assert used() == again
    assert used(board_sha256="another") == old
    assert used(methods=solver_methods() | {"coupling": "older"}) == old
    assert resolved(old, tmp_path / "missing.json", stored)[0] == old
    assert resolved(old, board, tmp_path / "missing.json")[0] == old


def test_order_of_saved_copper_does_not_matter_but_the_copper_does(geometry):
    shuffled, moved = copy.deepcopy(geometry), copy.deepcopy(geometry)
    for key in ("tracks", "vias", "pads", "planes"):
        shuffled[key].reverse()
    track = next(t for t in moved["tracks"] if t[1] == "ANT2")
    track[4] += 0.01
    for name in ("noise", "feeds", "critical", "sweeps"):
        kind = SIMULATIONS[name][1]
        assert structure(shuffled, kind) == structure(geometry, kind) != structure(moved, kind)


def test_stale_coupling_is_not_a_result(geometry, model, limits):
    points = [[mhz, -90] for mhz in (100, 119, 140, 900, 1070, 1200, 2300, 2500)]
    paths = {f"J4>{c}": points for c in ("J2", "J3")}
    fresh = coexist.Model(geometry, model, limits, {"structure": "x", "paths": paths}, "x")
    stale = coexist.Model(geometry, model, limits, {"structure": "old", "paths": paths}, "x")
    assert not any(r.status == "STALE" for r in fresh.run())
    old = {r.id: r for r in stale.run()}
    assert old["coexistence/coupling"].status == "STALE"
    assert old["coexistence/blocking/phone_link/adsb_1090"].status == "STALE"


def test_more_isolation_gives_as_much_more_margin(geometry, model, limits):
    def margin(*db):
        paths = {"J4>J2": [[f, v] for f, v in zip((2402, 2440, 2480), db, strict=True)]}
        run = coexist.Model(geometry, model, limits, {"structure": 1, "paths": paths}, 1).run()
        return {r.id: r.margin for r in run}["coexistence/blocking/phone_link/airband_voice"]

    assert margin(-70, -70, -70) - margin(-20, -20, -20) == pytest.approx(50)
    # 9.5 dBm tolerated, 0 dBm sent, -20 dB, + 1 dB for the simulation, 6 dB to spare
    assert margin(-20, -20, -20) == pytest.approx(22.5, abs=0.01)
    assert margin(-20, -70, -70) == margin(-70, -70, -20) == margin(-20, -20, -20)


def test_transmit_power_moves_blocking(geometry, model, limits):
    louder = copy.deepcopy(model)
    louder["phone_link"]["transmit_dbm"]["normal"] += 10
    a, b = (
        {r.id: r.margin for r in coexist.Model(geometry, m, limits).run()} for m in (model, louder)
    )
    key = "coexistence/blocking/phone_link/adsb_1090"
    assert a[key] - b[key] == pytest.approx(10)


def test_one_radio_for_phones_and_drones_is_never_a_pass(geometry, model, limits):
    run = {r.id: r for r in coexist.Model(geometry, model, limits).run()}
    assert run["coexistence/time sharing/phone_link/c5_remote_id"].status == "UNPROVEN"


def test_programs_must_agree_with_the_model(tmp_path, model):
    folder = tmp_path / "firmware"
    shutil.copytree(AUDIT.parent / "firmware", folder)
    assert {r.status for r in firmware.check(model, folder)} == {"PASS"}
    for name, old, new, broken in (
        ("main/main/CMakeLists.txt", "REQUIRES core", "REQUIRES core bt", "s3-radio-off"),
        ("drone/sdkconfig.defaults", "LEVEL_N0=y", "LEVEL_P9=y", "c5-power"),
        ("drone/main/phones.cpp", "tx_power = 0;", "tx_power = 9;", "c5-power"),
    ):
        text = (folder / name).read_text()
        assert old in text
        (folder / name).write_text(text.replace(old, new))
        found = {r.id: r.status for r in firmware.check(model, folder)}
        assert found[f"firmware/{broken}"] == "FAIL"
        (folder / name).write_text(text)


def test_a_replaced_source_is_still_compared():
    retired = {"s3_ble": {"now": "phone_link", "why": "w", "gone": ["c5_ble"]}}
    old = [
        row("coexistence/blocking/s3_ble/adsb_1090", "ASSUMED", 9).__dict__,
        row("coexistence/blocking/s3_ble/c5_ble").__dict__,
        row("frequency/s3_ble/c5_ble", "INFO", None).__dict__,
    ]
    names = ["coexistence/blocking/phone_link/adsb_1090", "frequency/phone_link/c5_ble"]
    found, note = renamed(old, retired)
    assert [r["id"] for r in found] == names and "1 of its checks ended" in note
    worse = regressions([row(names[0], "ASSUMED", 5)], found, 0.5)[0]
    assert worse == [(names[0], 9, 5)]
    assert renamed(found, retired) == (found, "")


def test_coupling_is_not_guessed_between_bands(geometry, model, limits):
    cache = {"structure": 1, "paths": {"U40-antenna>J3": [[978, -60], [1090, -60], [2440, -20]]}}
    m = coexist.Model(geometry, model, limits, cache, 1)
    assert m.path("U40-antenna", "J3", 1000)[2] == "SIMULATED"
    assert m.path("U40-antenna", "J3", 1700)[2] == "ASSUMED"


def test_trapezoid_harmonics():
    # A 1 MHz, 3.3 V square wave: the fundamental's peak is 2.1 V open, 11 mW available
    assert coexist.wave_level(1, 1, 3.3, 0.001) == pytest.approx(10.43, abs=0.05)
    # Beyond the edge's corner each decade costs 40 dB
    slow = [coexist.wave_level(f, 1, 3.3, 10) for f in (100, 1000)]
    assert slow[0] - slow[1] == pytest.approx(40, abs=0.01)


def test_stale_trace_coupling_is_flagged(geometry, model, limits):
    noise = {"structure": "old", "paths": {"lo>J3": [[977, -60], [979, -60]]}}
    run = coexist.Model(geometry, model, limits, noise=noise, copper="new").run()
    assert {r.id: r.status for r in run}["coexistence/in-band noise/lo/uat_978"] == "STALE"


def test_a_loosened_limit_is_reported(tmp_path):
    folder = tmp_path / "audit"
    folder.mkdir()
    for name in ("waivers.yaml", "model.yaml", "limits.yaml"):
        text = (AUDIT / name).read_text()
        if name == "limits.yaml":
            text = text.replace("desense_total_db: {max: 1.0", "desense_total_db: {max: 0.5")
        (folder / name).write_text(text)
    assert changed_rules(tmp_path) == ["limits.yaml, coexistence.desense_total_db.max: 0.5 to 1.0"]


def test_cache_goes_stale_with_the_layout_or_the_method(tmp_path, geometry):
    assert {r.status for r in cached(geometry, 1, tmp_path)[0]} == {"NOT RUN"}
    row = {"id": "x", "group": "x", "status": "PASS", "label": "SIMULATED", "summary": "x"}
    good = {"structure": structure(geometry, "feeds"), "method": method("feeds"), "results": [row]}

    def status(**change):
        (tmp_path / "feeds.json").write_text(json.dumps(good | change))
        return next(r.status for r in cached(geometry, 1, tmp_path)[0] if r.id == "x")

    assert status() == "PASS"
    assert status(structure="another layout") == "STALE"
    assert status(method="another solver setup or limit") == "STALE"


def test_simulated_coupling_with_assumed_antennas_is_not_a_clean_pass(geometry, model, limits):
    points = [[mhz, -120] for mhz in (2402, 2440, 2480)]
    paths = {f"J4>{c}": points for c in ("J2", "J3")}
    run = coexist.Model(geometry, model, limits, {"structure": 1, "paths": paths}, 1).run()
    found = {r.id: r for r in run}["coexistence/blocking/phone_link/adsb_1090"]
    assert found.margin > 0 and found.status == "ASSUMED"


def test_solver_checks_are_needed(tmp_path):
    assert {r.status for r in solver_checks(tmp_path)} == {"NOT RUN"}
    good = {"quantity": "x", "error": 0.1, "allowed": 1, "unit": "%", "ok": True}
    for change, status in (
        ({"method": method("solvers")}, "PASS"),
        ({"method": method("solvers"), "ok": False}, "FAIL"),
        ({"method": "another version"}, "STALE"),
    ):
        (tmp_path / "elmer.json").write_text(json.dumps(good | change))
        assert {r.id: r.status for r in solver_checks(tmp_path)}["solver/elmer"] == status


def test_trace_error_covers_the_mesh_change(model):
    """The allowance must stay above what the two meshes of the noise runs really differ by."""
    noise = json.loads((AUDIT / "results/noise.json").read_text())
    limit = load("limits.yaml")["solver_quality"]["mesh_change_s21_db"]["max"]
    moved = max(limit - r["margin"] for r in noise["results"])
    assert model["trace_coupling_error_db"]["assume"] >= moved


def test_front_filter_is_credited_only_while_fitted(geometry, model, limits):
    bare = copy.deepcopy(geometry)
    del bare["parts"]["FL4"]
    fitted, without = (
        {r.id: r.margin for r in coexist.Model(g, model, limits).run()} for g in (geometry, bare)
    )
    stop = {k: v["assume"] for k, v in model["front_filter"]["rejection_db"].items()}
    for name, credit in (
        ("blocking/phone_link/adsb_1090", stop["phone_link"]),
        ("max safe input/phone_link/adsb_1090_module", stop["phone_link"]),
        ("intermodulation/phone_link+lte_66/uat_978", 2 * stop["lte_66"] + stop["phone_link"]),
        ("blocking/phone_link/airband_voice", 0),
    ):
        name = f"coexistence/{name}"
        assert abs(fitted[name] - without[name] - credit) < 1e-6
