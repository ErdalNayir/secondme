"""Smoke tests for the built-in health and system endpoints."""


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200


def test_system_info(client):
    response = client.get("/api/v1/system/info")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert "integrations" in body["data"]
