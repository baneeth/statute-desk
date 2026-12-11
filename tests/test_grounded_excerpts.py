"""Exact source checking prevents correct identifiers from laundering a wrong penalty amount."""
import sqlite3
from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace
import json

import pytest

from app.qa import verify_grounded_answer, answer_question, OpenAICompatibleLLM, get_passage_catalog, _build_messages, prepare_model_answer, _passage_catalog
from app.retrieval import RetrievedSection
from test_qa_and_app import seeded_db, SequenceMockLLM


@pytest.fixture
def schedule_context(seeded_db):
    conn, cfg, embedder = seeded_db
    original = sqlite3.connect((Path(__file__).resolve().parents[1] / "data/legal.db").as_uri()+"?mode=ro", uri=True)
    text = original.execute("SELECT text FROM sections WHERE act_code='DPDP Act' AND section_number='Schedule'").fetchone()[0]
    original.close()
    did = conn.execute("SELECT id FROM documents WHERE act_code='DPDP Act'").fetchone()[0]
    cur = conn.execute("INSERT INTO sections(document_id,act_code,section_number,title,text,is_schedule,sort_order) VALUES (?,'DPDP Act','Schedule','THE SCHEDULE',?,1,99)",(did,text))
    conn.commit()
    hit = RetrievedSection(cur.lastrowid,"DPDP Act","Schedule","THE SCHEDULE",None,text,False,True,0,0,None,None,"")
    row = next(line for line in text.splitlines() if line.startswith("1."))
    return conn, hit, row


def test_exact_penalty_row_is_accepted(schedule_context):
    conn, hit, row = schedule_context
    result = verify_grounded_answer(conn, f'"{row}" [DPDP Act Schedule]', [hit], prompt_context=hit.text)
    assert result.valid


def test_valid_citation_cannot_hide_changed_amount(schedule_context):
    conn, hit, row = schedule_context
    changed = row.replace("two hundred and fifty", "two hundred")
    assert changed != row
    result = verify_grounded_answer(conn, f'"{changed}" [DPDP Act Schedule]', [hit], prompt_context=hit.text)
    assert not result.valid
    assert any("exactly match" in error for error in result.errors)


def test_penalty_quote_must_preserve_whole_breach_row(schedule_context):
    conn, hit, row = schedule_context
    amount_only = row.split("Penalty:",1)[1].strip()
    result = verify_grounded_answer(conn, f'"{amount_only}" [DPDP Act Schedule]', [hit], prompt_context=hit.text)
    assert not result.valid
    assert any("complete relevant penalty-table row" in error for error in result.errors)


def test_source_quote_must_be_in_actual_prompt(schedule_context):
    conn, hit, row = schedule_context
    result = verify_grounded_answer(conn, f'"{row}" [DPDP Act Schedule]', [hit], prompt_context="THE SCHEDULE")
    assert not result.valid
    assert any("actual model context" in error for error in result.errors)


def test_unverified_paraphrase_is_retried_for_exact_evidence(seeded_db):
    conn, cfg, embedder = seeded_db
    body = conn.execute("SELECT text FROM sections WHERE act_code='IT Act' AND section_number='43A'").fetchone()[0].split("\n",1)[1]
    class Selector:
        def __init__(self): self.calls=[]
        def complete(self, messages):
            self.calls.append(messages)
            if len(self.calls)==1:return "Compensation may be available [IT Act s.43A]."
            selected=next(item for item in get_passage_catalog(messages) if item['text']==body)
            return json.dumps([selected['id']])
    llm = Selector()
    response = answer_question(conn,"compensation for sensitive personal data",embedder,llm,replace(cfg,llm=replace(cfg.llm,extractive_answers=True)))
    assert not response.refused
    assert response.retries_used == 1
    assert "passage IDs" in llm.calls[1][-1]["content"]
    assert body in response.answer_text


def test_output_limit_is_a_service_error_not_a_partial_legal_answer(seeded_db):
    _, cfg, _ = seeded_db
    client = OpenAICompatibleLLM(replace(cfg,llm=replace(cfg.llm,api_key="local-test")))
    choice = SimpleNamespace(finish_reason="length",message=SimpleNamespace(content="An incomplete answer"))
    client._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **_: SimpleNamespace(choices=[choice]))))
    with pytest.raises(RuntimeError, match="output limit"):
        client.complete([{"role":"user","content":"A test question"}])


def test_unknown_passage_selection_cannot_invent_a_source(schedule_context):
    conn, hit, row = schedule_context
    messages, _, _ = _build_messages("What is the breach penalty?", [hit])
    rendered, result = prepare_model_answer(conn, '["P99999"]', messages, [hit])
    assert not result.valid
    assert rendered == ""


def test_selected_passage_is_rendered_from_source_without_model_copying(schedule_context):
    conn, hit, row = schedule_context
    messages, _, _ = _build_messages("What is the breach penalty?", [hit])
    entry = next(item for item in get_passage_catalog(messages) if item['text']==row)
    rendered, result = prepare_model_answer(conn, json.dumps([entry['id']]), messages, [hit])
    assert result.valid
    assert rendered == f'"{row}" [DPDP Act Schedule]'


def test_context_budget_does_not_cut_a_condition_away_from_its_remedy(schedule_context):
    _, hit, _ = schedule_context
    original = sqlite3.connect((Path(__file__).resolve().parents[1] / "data/legal.db").as_uri()+"?mode=ro",uri=True)
    text = original.execute("SELECT text FROM sections WHERE act_code='IT Act' AND section_number='43A'").fetchone()[0]
    original.close()
    source = replace(hit,act_code="IT Act",section_number="43A",is_schedule=False,text=text,matched_chunk="")
    paragraph = text.splitlines()[1]
    assert "shall be liable to pay damages" in paragraph
    catalog = _passage_catalog("compensation for negligent data protection", [source], max_section_chars=80)
    assert paragraph in catalog[0]["text"]
    assert catalog[0]["text"] == text.split("\n", 1)[1]


def test_subsection_list_retains_its_operative_consequence(schedule_context):
    _, hit, _ = schedule_context
    body = "(1) Where the law requires—\n(a) a filing;\n(b) a payment,\nthe requirement is satisfied by the prescribed electronic form."
    source = replace(hit, act_code="IT Act", section_number="6", is_schedule=False,
        title="Government filings", text="6. Government filings\n" + body + "\n(2) Regulations may prescribe the format.")
    catalog = _passage_catalog("filing and payment", [source], max_section_chars=30)
    assert len(catalog) == 1
    assert catalog[0]["text"] == body


def test_unnumbered_provision_retains_all_lettered_conditions(schedule_context):
    _, hit, _ = schedule_context
    body = "A requirement is satisfied if—\n(a) the information is electronic; and\n(b) it remains accessible."
    source = replace(hit, act_code="IT Act", section_number="4", is_schedule=False,
        title="Electronic records", text="4. Electronic records\n" + body)
    catalog = _passage_catalog("accessibility", [source], max_section_chars=20)
    assert catalog[0]["text"] == body


def test_requested_unloaded_act_cannot_be_replaced_by_a_different_act(schedule_context):
    conn, hit, _ = schedule_context
    messages, _, _ = _build_messages("What is the fine under the Companies Act?", [hit])
    rendered, result = prepare_model_answer(conn, '["P1"]', messages, [hit])
    assert not result.valid
    assert not rendered
    assert any("not loaded as a document" in error for error in result.errors)


def test_requested_loaded_act_remains_supported(schedule_context):
    conn, hit, row = schedule_context
    messages, _, _ = _build_messages("What is the security breach penalty under the DPDP Act?", [hit])
    entry = next(item for item in get_passage_catalog(messages) if item['text']==row)
    _, result = prepare_model_answer(conn, json.dumps([entry['id']]), messages, [hit])
    assert result.valid
