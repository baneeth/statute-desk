"""Official rule parsing, preview validation and atomic index updates."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.imports import parse_source, index_document
from app.main import create_app
from app.parser import ParsedDocument, ParsedSection
from test_qa_and_app import seeded_db, SequenceMockLLM


def test_bundled_rule_numbers_schedules_and_wrapped_headings():
    root = Path(__file__).resolve().parents[1]
    dpdp = parse_source(root / "corpus/dpdp_rules_2025.pdf", "DPDP Rules")
    it = parse_source(root / "corpus/it_rules_2021_updated_2026.pdf", "IT Rules")
    assert len(dpdp.sections) == 30
    assert len(it.sections) == 24
    assert {str(n) for n in range(1, 24)}.issubset({s.section_number for s in dpdp.sections})
    assert {"3A", "4A", "4B", "4C", "Schedule"}.issubset({s.section_number for s in it.sections})
    eleven = next(s for s in dpdp.sections if s.section_number == "11")
    assert eleven.title.endswith("lawful guardian")
    assert "(2)" not in eleven.title
    seven = next(s for s in dpdp.sections if s.section_number == "7")
    assert "seventy-two hours" in seven.text
    first = dpdp.sections[0]
    assert "eighteen months" in first.text
    assert next(s for s in it.sections if s.section_number == "3").title == "Due diligence by an intermediary"


def test_import_preview_rejects_unofficial_urls_and_invalid_files(seeded_db):
    _, cfg, embedder = seeded_db
    client = TestClient(create_app(cfg, embedder, SequenceMockLLM([])))
    for url in ["https://evil.example/meity.gov.in", "http://meity.gov.in/source", "https://meity.gov.in.evil.example/source"]:
        assert client.post("/imports/preview", data={"act_code": "IT Act", "source_url": url}, files={"file": ("law.html", b"<h2>1. Title</h2>", "text/html")}).status_code == 422
    assert client.post("/imports/preview", data={"act_code": "IT Act", "source_url": "https://www.meity.gov.in/law"}, files={"file": ("law.exe", b"hello", "application/octet-stream")}).status_code == 422


def test_html_preview_confirm_preserves_other_documents(seeded_db):
    conn, cfg, embedder = seeded_db
    client = TestClient(create_app(cfg, embedder, SequenceMockLLM([])))
    data = b'<html><h2>1. Short title</h2><p>This is the short title.</p><h2>2. Definitions</h2><p>Term means its definition.</p></html>'
    preview = client.post("/imports/preview", data={"act_code": "IT Rules", "source_url": "https://www.meity.gov.in/law"}, files={"file": ("law.html", data, "text/html")})
    assert preview.status_code == 200
    assert "2 provisions detected" in preview.text
    import re
    action = re.search(r'action="(/imports/[0-9a-f]+/confirm)"', preview.text)[1]
    assert client.post(action, follow_redirects=False).status_code == 303
    assert conn.execute("SELECT COUNT(*) FROM sections WHERE act_code='IT Act'").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM sections WHERE act_code='IT Rules'").fetchone()[0] == 2
    assert client.post(action).status_code == 404


def test_index_failure_rolls_back_chunks_and_fts(seeded_db):
    conn, _, embedder = seeded_db
    before = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    document = ParsedDocument("IT Act", "Truncated source", "short.html", [ParsedSection("IT Act", "43A", "Compensation", None, "Short replacement")])
    with pytest.raises(ValueError, match="omits existing"):
        index_document(conn, document, embedder)
    assert conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == before
    assert conn.execute("SELECT COUNT(*) FROM chunks_fts").fetchone()[0] == before
    assert "negligent" in conn.execute("SELECT text FROM sections WHERE section_number='43A'").fetchone()[0]
