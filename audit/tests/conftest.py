import json
import os
from pathlib import Path

import pytest
from rfaudit.common import load


@pytest.fixture(scope="session")
def geometry():
    path = Path(os.environ.get("AUDIT_WORK", "build/audit")) / "geometry.json"
    if not path.exists():
        pytest.fail("Run `make audit` first. It extracts the copper these tests need.")
    return json.loads(path.read_text())


@pytest.fixture(scope="session")
def model():
    return load("model.yaml")


@pytest.fixture(scope="session")
def limits():
    return load("limits.yaml")
