"""Synthetic USB records test the C5 tooling. No hardware results."""

import pytest
from c5_capture import SOURCES, analyze


def status(t, counts="0,0,0,0,0", mode="both-hop"):
    return [
        f"S,{t},{mode},1,0,US,0,2,0,6",
        f"F,{t},0,0,0,0",
        *[f"C,{t},{source}," + (counts if source == "w6" else "0,0,0,0,0") for source in SOURCES],
    ]


def capture(*rows):
    return [f"T01,{i},0,{row}\n" for i, row in enumerate(rows)]


def test_retune_error_is_visible_even_if_next_hop_succeeds():
    rows = capture(
        *status(1, "20,10,2,8,0"),
        "H,10,20,21,149,220,260,0,6",
        "H,220000,220300,220500,6,220,0,0,6",
        "D,220501,221000,w6,2,255,-66,1",
        "D,221000,221100,w6,2,0,-66,0",
        "H,440000,440300,440500,44,220,0,0,44",
        *status(1000001, "28,13,3,9,1"),
    )
    report = analyze(rows)
    assert report["elapsed_us"] == 1000000
    assert report["tunes"]["149"]["set_errors"] == 1
    assert report["tunes"]["149"]["mismatches"] == 1
    assert report["tunes"]["6"]["max_set_us"] == 300
    assert report["tunes"]["6"]["configured_us"] == 219500
    assert report["tunes"]["149"]["finished_visits"] == 0
    assert report["receiver_delta"]["w6"] == {
        "callbacks": 8,
        "payloads": 3,
        "queue_drops": 1,
        "uart_accepted": 1,
        "uart_errors": 1,
    }


def test_fixed_channel_and_ble_control():
    rows = capture(*status(100, mode="wifi-149"), *status(200, mode="wifi-149"))
    assert analyze(rows)["status"]["wrong_fixed_channel"] == 2
    rows = capture(*status(100, mode="ble"), *status(200, mode="ble"))
    assert analyze(rows)["tunes"] == {}


@pytest.mark.parametrize("fault", ["usb", "loss", "reset", "tail", "delivery", "mode", "reboot"])
def test_bad_captures_are_not_scored(fault):
    rows = capture(*status(10), *status(20))
    if fault == "usb":
        rows[-1] = rows[-1].replace(",0,C,", ",1,C,")
    elif fault == "loss":
        del rows[4]
    elif fault == "reset":
        rows = capture(*status(10, "11,1,0,1,0"), *status(20))
    elif fault == "tail":
        rows.pop()
    elif fault == "delivery":
        rows = capture(*status(10), *status(20, "1,1,0,1,0"))
    elif fault == "mode":
        rows = capture(*status(10), *status(20, mode="ble"))
    elif fault == "reboot":
        rows = capture(*status(10), *status(2))
    with pytest.raises(ValueError):
        analyze(rows)


def test_malformed_callback_metadata():
    with pytest.raises(ValueError, match="delivery"):
        analyze(capture(*status(10), "D,11,12,w6,2,-1,-9,1", *status(20)))


@pytest.mark.parametrize("row", ["D,1,8,w6,2,1,-30,1", "D,1,18,w6,0,1,-30,1"])
def test_impossible_delivery_order_or_phy(row):
    with pytest.raises(ValueError, match="delivery"):
        analyze(capture(*status(10), row, *status(20, "1,1,0,1,0")))


def test_old_callback_can_be_written_later():
    analyze(capture(*status(10, "1,1,0,0,0"), "D,1,18,w6,2,1,-30,1", *status(20, "1,1,0,1,0")))


def test_disabled_radio_and_unaccounted_uart():
    with pytest.raises(ValueError, match="disabled radio"):
        analyze(capture("H,1,2,3,6,0,0,0,6", *status(10, mode="ble"), *status(20, mode="ble")))
    with pytest.raises(ValueError, match="Impossible UART"):
        analyze(capture(*status(10), "D,11,12,w6,2,1,-30,1", *status(20, "1,0,0,1,0")))


def test_unavailable_ble_rssi_is_still_an_event():
    second = [s.replace("b1,0,0,0,0,0", "b1,1,1,0,1,0") for s in status(20)]
    report = analyze(capture(*status(10), "D,11,12,b1,0,1,127,1", *second))
    assert report["status"]["ble_rssi_unavailable"] == 1
    assert report["receiver_delta"]["b1"]["uart_accepted"] == 1
