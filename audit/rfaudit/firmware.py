"""The coexistence model holds only if the programs keep to it: one 2.4 GHz radio, at this power."""

import re

from .common import ROOT, Result

RADIO_PARTS = ("bt", "esp_wifi")


def check(model, folder=ROOT / "firmware"):
    link, results = model["phone_link"], []

    def add(name, good, text):
        status = "PASS" if good else "FAIL"
        results.append(Result(f"firmware/{name}", "firmware", status, "CALCULATED", text))

    files = [folder / "main/main/CMakeLists.txt", folder / "core/CMakeLists.txt"]
    words = set(re.findall(r"[\w-]+", " ".join(f.read_text() for f in files)))
    used = [part for part in RADIO_PARTS if part in words]
    text = f"The S3 program uses {', '.join(used)}" if used else "The S3 program has no radio parts"
    add("s3-radio-off", not used, text)

    settings = (folder / "drone/sdkconfig.defaults").read_text()
    found = re.findall(r"^CONFIG_BT_LE_DFT_TX_POWER_LEVEL_([NP])(\d+)=y", settings, re.M)
    default = [int(n) * (-1 if sign == "N" else 1) for sign, n in found]
    code = (folder / "drone/main/phones.cpp").read_text()
    advertised = [int(n) for n in re.findall(r"tx_power = (-?\d+);", code)]
    wanted = link["transmit_dbm"]["normal"]
    good = default == advertised == [wanted]
    text = f"The C5 is set to {default} dBm, advertises at {advertised}, the model has {wanted}"
    add("c5-power", good, text)
    return results
