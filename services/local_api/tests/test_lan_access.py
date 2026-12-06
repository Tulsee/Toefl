from ipaddress import IPv4Interface

from fastapi.testclient import TestClient

from app import config
from app.main import app
from conftest import HEADERS


def test_same_subnet_can_open_bandwise_and_use_its_api(client, monkeypatch):
    address = "192.168.1.69"
    url = f"http://{address}:8765"
    phone = TestClient(app, base_url=url, client=("192.168.1.70", 55000))

    assert phone.get("/api/health").status_code == 403
    monkeypatch.setattr(config, "LAN_INTERFACE", IPv4Interface(f"{address}/24"))
    assert phone.get("/api/health").json()["ok"]
    assert phone.get("/api/resources").json()["entries"]
    laptop = TestClient(app, base_url="http://127.0.0.1:8765", client=("127.0.0.1", 55001))
    assert laptop.get("/api/health").json()["ok"]
    assert phone.put("/api/settings", json={}, headers={**HEADERS, "Origin": url}).is_success
    assert phone.put("/api/settings", json={}, headers={**HEADERS, "Origin": f"http://{address}:9999"}).status_code == 403
    assert phone.get("/api/health", headers={"Host": "other.test"}).status_code == 403

    outside = TestClient(app, base_url=url, client=("192.168.2.70", 55000))
    result = outside.get("/api/health", headers={"X-Forwarded-For": "192.168.1.70"})
    assert result.status_code == 403
    assert result.json()["detail"]["code"] == "forbidden_network"
