from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)


def test_info():
    r = client.get("/api/info")
    assert r.status_code == 200 and "name" in r.json()


def test_run_smoke():
    # Runs in mock mode without a key; real OpenAI mode when OPENAI_API_KEY is set.
    r = client.post("/api/run", json={"input": "Create notes/todo.txt with 'buy milk', then list the notes folder"})
    assert r.status_code == 200
    b = r.json()
    assert "answer" in b and "steps" in b and "llm_mode" in b
