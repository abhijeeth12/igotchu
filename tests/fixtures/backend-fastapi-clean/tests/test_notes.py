from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_requires_auth():
    assert client.get("/notes/00000000-0000-0000-0000-000000000000").status_code == 401


def test_health():
    assert client.get("/healthz").status_code == 200
