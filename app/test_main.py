from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "kubepulse-api"}

def test_metrics_endpoint():
    # Trigger one request first so custom metrics are populated
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "kubepulse_requests_total" in response.text
    assert "kubepulse_request_duration_seconds" in response.text