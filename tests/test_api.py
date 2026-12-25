
from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "environment": "development",
    }


def test_root_endpoint():
    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "message" in response.json()


def test_evaluate_without_provider():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/evaluate",
            json={
                "candidate_goals": {
                    "main_goal": "learn_new_skill",
                    "interested_program": "python_with_ai",
                    "joining_timeline": "immediately",
                }
            },
        )

    assert response.status_code == 503
