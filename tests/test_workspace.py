"""Research persistence, isolation, source snapshots, login and input validation."""
import json
import re
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import AuthConfig
from app.main import create_app
from app.security import hash_password
from test_qa_and_app import seeded_db, SequenceMockLLM


@pytest.fixture
def workspace(seeded_db):
    conn, cfg, embedder = seeded_db
    app = create_app(cfg, embedder, SequenceMockLLM([
        "A negligent body corporate may owe compensation [IT Act s.43A]."
    ]))
    return TestClient(app), conn, cfg


def create(client, name="Matter Alpha"):
    response = client.post("/threads", data={"name": name}, follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"]


def test_library_tree_search_full_text_and_missing(workspace):
    client, conn, _ = workspace
    assert "The Information Technology Act" in client.get("/library").text
    assert "CHAPTER IX" in client.get("/library/IT%20Act").text
    text = client.get("/library/IT%20Act/43A").text
    assert "Where a body corporate" in text
    assert "43A" in client.get("/library", params={"q": "compensation"}).text
    assert "No provisions match" in client.get("/library", params={"q": "zzzzzz"}).text
    assert client.get("/library/Unknown").status_code == 404
    assert client.get("/library/IT%20Act/999").status_code == 404
    conn.execute("UPDATE sections SET is_omitted=1 WHERE section_number='66A'")
    conn.commit()
    assert "Omitted provision" in client.get("/library/IT%20Act/66A").text


@pytest.mark.parametrize("name", ["", "   ", "x" * 121])
def test_reject_invalid_thread_names_with_visible_errors(workspace, name):
    client, conn, _ = workspace
    response = client.post("/threads", data={"name": name})
    assert response.status_code == 422
    assert "between 1 and 120" in response.text
    assert conn.execute("SELECT COUNT(*) FROM threads").fetchone()[0] == 0


def test_empty_states_and_escaped_names(workspace):
    client, _, _ = workspace
    assert "No research threads yet" in client.get("/threads").text
    path = create(client, "<script>alert(1)</script>")
    response = client.get(path)
    assert "&lt;script&gt;" in response.text
    assert "No answers saved" in response.text
    assert "No pinned provisions" in response.text
    assert "No questions have been saved" in client.get(path + "/note").text


def test_save_answer_and_print_note_exact_snapshots(workspace):
    client, conn, _ = workspace
    path = create(client)
    answer = client.post("/ask", data={"question": "What compensation applies to sensitive personal data protection?"})
    assert answer.status_code == 200
    aid = conn.execute("SELECT MAX(id) FROM answers").fetchone()[0]
    original = conn.execute("SELECT text FROM sections WHERE section_number='43A'").fetchone()[0]
    # The generation-time snapshot must survive an intervening source update before the user saves.
    conn.execute("UPDATE sections SET text='Changed before saving' WHERE section_number='43A'")
    conn.commit()
    for _ in range(2):
        assert client.post(path + "/entries", data={"answer_id": aid}, follow_redirects=False).status_code == 303
    assert conn.execute("SELECT COUNT(*) FROM thread_entries").fetchone()[0] == 1
    conn.execute("UPDATE sections SET text='Changed after saving' WHERE section_number='43A'")
    conn.commit()
    note = client.get(path + "/note")
    assert original in note.text
    assert "Changed after saving" not in note.text
    assert "Changed before saving" not in note.text
    assert "@media print" in note.text
    assert "window.print()" in note.text
    assert "[IT Act s.43A]" in note.text


def test_pins_idempotent_unpin_and_snapshot(workspace):
    client, conn, _ = workspace
    path = create(client)
    row = conn.execute("SELECT id,text FROM sections WHERE section_number='43A'").fetchone()
    for _ in range(2):
        response = client.post(path + "/pins", data={"section_id": row["id"]}, follow_redirects=False)
        assert response.status_code == 303
    assert conn.execute("SELECT COUNT(*) FROM pins").fetchone()[0] == 1
    assert row["text"] in client.get(path + "/note").text
    assert client.post(path + "/pins", data={"section_id": 99999}).status_code == 404
    assert client.post(path + "/pins", data={"section_id": "no"}).status_code == 422
    client.post(path + f"/pins/{row['id']}/remove")
    assert conn.execute("SELECT COUNT(*) FROM pins").fetchone()[0] == 0


def test_other_users_cannot_read_threads_save_answers_or_pin(workspace):
    client, conn, _ = workspace
    path = create(client)
    conn.execute("UPDATE threads SET owner='someone-else'")
    conn.commit()
    for suffix in ["", "/note"]:
        assert client.get(path + suffix).status_code == 404
    assert client.post(path + "/pins", data={"section_id": 1}).status_code == 404
    assert client.post(path + "/entries", data={"answer_id": 1}).status_code == 404


def test_printed_note_keeps_66a_status_annotation(workspace):
    client, conn, _ = workspace
    path = create(client)
    section_id = conn.execute("SELECT id FROM sections WHERE section_number='66A'").fetchone()[0]
    assert client.post(path + "/pins", data={"section_id": section_id}, follow_redirects=False).status_code == 303
    note = client.get(path + "/note")
    assert "Shreya Singhal" in note.text
    assert "This annotation is not statutory source text" in note.text


def test_answer_ownership_and_input_limits(workspace):
    client, conn, _ = workspace
    path = create(client)
    client.post("/ask", data={"question": "compensation for sensitive personal data"})
    aid = conn.execute("SELECT MAX(id) FROM answers").fetchone()[0]
    conn.execute("UPDATE answer_owners SET owner='someone-else'")
    conn.commit()
    assert client.post(path + "/entries", data={"answer_id": aid}).status_code == 404
    for value in [" ", "x" * 4001]:
        result = client.post("/ask", data={"question": value})
        assert result.status_code == 422
        assert "4,000" in result.text
    assert client.get("/library", params={"q": "x" * 301}).status_code == 422


def token(response):
    return re.search(r'name="csrf_token" value="([^"]+)"', response.text)[1]


def test_login_logout_csrf_and_session_isolation(seeded_db):
    conn, cfg, embedder = seeded_db
    conn.execute("INSERT INTO users(username,password_hash) VALUES (?,?)", ("associate", hash_password("correct-password-123")))
    conn.commit()
    app = create_app(replace(cfg, auth=AuthConfig(enabled=True)), embedder, SequenceMockLLM([]))
    client = TestClient(app)
    assert client.get("/threads", follow_redirects=False).status_code == 303
    assert client.get("/health").status_code == 200
    login_token = token(client.get("/login"))
    assert client.post("/login", data={"username": "associate", "password": "correct-password-123"}).status_code == 403
    bad = client.post("/login", data={"csrf_token": login_token, "username": "associate", "password": "bad"})
    assert bad.status_code == 401
    response = client.post("/login", data={"csrf_token": login_token, "username": "associate", "password": "correct-password-123"})
    assert response.status_code == 200
    assert "Research, with a reference" in response.text
    new_token = token(response)
    assert new_token != login_token
    assert client.post("/threads", data={"csrf_token": new_token, "name": "Private matter"}).status_code == 200
    assert client.post("/logout", data={"csrf_token": new_token}, follow_redirects=False).status_code == 303
    assert client.get("/threads", follow_redirects=False).status_code == 303
    assert client.get("/library", follow_redirects=False).headers["location"] == "/login"


def test_evaluation_dataset_matches_corpus_and_excludes_calibration():
    root = Path(__file__).resolve().parents[1]
    items = json.loads((root / "eval/questions.json").read_text())
    calibration = set(re.findall(r"- `[^`]+`: (.+)", (root / "CALIBRATION.md").read_text()))
    assert len(items) == 40
    assert len({i["id"] for i in items}) == 40
    assert sum(i["should_refuse"] for i in items) == 5
    assert not ({i["question"] for i in items} & calibration)
    import sqlite3
    conn = sqlite3.connect((root / "data/legal.db").as_uri() + "?mode=ro", uri=True)
    for item in items:
        assert bool(item["expected_sections"]) != item["should_refuse"]
        for ref in item["expected_sections"]:
            assert conn.execute("SELECT 1 FROM sections WHERE act_code=? AND section_number=?", ref.split(":")).fetchone()
    conn.close()


def test_usage_records_success_and_model_failure(workspace):
    client, conn, _ = workspace
    client.post("/ask", data={"question": "compensation sensitive personal data"})
    assert conn.execute("SELECT status FROM usage_events ORDER BY id DESC").fetchone()[0] == "answered"
    # Exhausted mock response is an intentional model error; it must not be shown as a legal refusal.
    response = client.post("/ask", data={"question": "compensation sensitive personal data"})
    assert response.status_code == 503
    assert "No answer was generated" in response.text
    assert conn.execute("SELECT status FROM usage_events ORDER BY id DESC").fetchone()[0] == "error"


def test_bundled_evaluation_requires_complete_evidence(workspace, tmp_path):
    client, _, _ = workspace
    path = tmp_path / "bundled.json"
    client.app.state.bundled_evaluation_path = path
    assert client.get("/evaluation/bundled").status_code == 404
    path.write_text(json.dumps({"status": "running", "results": []}))
    assert client.get("/evaluation/bundled/json").status_code == 404
    # A synthetic file is used only in this isolated route test, never as release evidence.
    record = dict(id="fixture", question="Fixture question", expected_sections=["IT Act:43A"],
        citations=["IT Act:43A"], should_refuse=False, passed=True, status="answered", elapsed_seconds=0)
    path.write_text(json.dumps(dict(status="completed", model="test-model", citation_accuracy=100,
        correct_refusal_rate=100, results=[record] * 40)))
    result = client.get("/evaluation/bundled")
    assert result.status_code == 200
    assert "Bundled measured run" in result.text
    assert '/library/IT%20Act/43A' in result.text
    assert "View bundled measured results" in client.get("/evaluation").text
    assert client.get("/evaluation/bundled/json").json()["model"] == "test-model"
