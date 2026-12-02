import os
import tempfile

# Isolated learner data for the whole test run; must be set before the app is imported.
os.environ["BANDWISE_DATA_DIR"] = tempfile.mkdtemp(prefix="bandwise-test-")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

HEADERS = {"X-Bandwise": "1"}


@pytest.fixture(scope="session")
def client():
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c
