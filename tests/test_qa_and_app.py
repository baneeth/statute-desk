"""Tests for hybrid retrieval, citation checker with 1 retry, refusal path, and FastAPI UI."""

from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import AppConfig, AuthConfig, CorpusConfig, DatabaseConfig, LLMConfig, RetrievalConfig
from app.db import get_connection, init_db
from app.main import create_app
from app.qa import REFUSAL_MESSAGE, _build_messages, _is_llm_refusal, answer_question, verify_citations
from app.retrieval import expand_cross_references, retrieve_sections
from app.config import RerankerConfig
from dataclasses import replace


class FakeEmbedder:
    """Deterministic keyword-hashed embedder so tests run fast without API keys or GPU."""

    # Map semantic clusters to orthogonal unit-basis directions
    _TOPICS = {
        "sensitive": 0,
        "protect": 0,
        "compensation": 0,
        "body": 0,
        "43a": 0,
        "terrorism": 1,
        "sovereignty": 1,
        "66f": 1,
        "fiduciary": 2,
        "breach": 2,
        "safeguards": 2,
        "children": 2,
        "offensive": 3,
        "messages": 3,
        "66a": 3,
    }

    def encode(
        self,
        sentences: list[str],
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ) -> np.ndarray:
        vecs = []
        for text in sentences:
            v = np.zeros(8, dtype=np.float32)
            low = text.lower()
            matched = False
            for kw, idx in self._TOPICS.items():
                if kw in low:
                    v[idx] += 1.0
                    matched = True
            if not matched:
                # Off-topic direction orthogonal to all corpus topics
                v[7] = 1.0
            norm = float(np.linalg.norm(v))
            if normalize_embeddings and norm > 0:
                v = v / norm
            vecs.append(v)
        return np.vstack(vecs)


class SequenceMockLLM:
    """Mock LLM returning a predefined sequence of responses and recording prompts."""

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls: list[list[dict[str, str]]] = []

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        if not self._responses:
            raise AssertionError("Unexpected extra LLM call")
        return self._responses.pop(0)


@pytest.fixture()
def seeded_db(tmp_path):
    db_path = tmp_path / "test_legal.db"
    conn = get_connection(db_path)
    init_db(conn)
    embedder = FakeEmbedder()

    cur1 = conn.execute(
        "INSERT INTO documents (act_code, act_title, source_file) VALUES (?, ?, ?)",
        ("IT Act", "The Information Technology Act, 2000", "it_act_2000_updated.pdf"),
    )
    doc_it = int(cur1.lastrowid)
    cur2 = conn.execute(
        "INSERT INTO documents (act_code, act_title, source_file) VALUES (?, ?, ?)",
        ("DPDP Act", "The Digital Personal Data Protection Act, 2023", "dpdp_act_2023.pdf"),
    )
    doc_dpdp = int(cur2.lastrowid)

    sections = [
        (
            doc_it,
            "IT Act",
            "43A",
            "Compensation for failure to protect data",
            "CHAPTER IX",
            "43A. Compensation for failure to protect data\nWhere a body corporate is negligent in maintaining reasonable security practices to protect sensitive personal data...",
            0,
            0,
            1,
        ),
        (
            doc_it,
            "IT Act",
            "66F",
            "Punishment for cyber terrorism",
            "CHAPTER XI",
            "66F. Punishment for cyber terrorism\nWhoever with intent to threaten the unity, integrity, security or sovereignty of India...",
            0,
            0,
            2,
        ),
        (
            doc_dpdp,
            "DPDP Act",
            "8",
            "General obligations of Data Fiduciary",
            "CHAPTER II",
            "8. General obligations of Data Fiduciary\n(5) A Data Fiduciary shall protect personal data by taking reasonable security safeguards to prevent personal data breach.",
            0,
            0,
            3,
        ),
        (
            doc_it,
            "IT Act",
            "66A",
            "Punishment for sending offensive messages through communication service, etc",
            "CHAPTER XI",
            "66A. Punishment for sending offensive messages through communication service, etc\nAny person who sends, by means of a computer resource or a communication device, any information that is grossly offensive...",
            0,
            0,
            4,
        ),
    ]

    for row in sections:
        scur = conn.execute(
            """
            INSERT INTO sections (
                document_id, act_code, section_number, title, chapter, text, is_omitted, is_schedule, sort_order
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        sec_id = int(scur.lastrowid)
        # Insert 2 chunks for 43A to verify section-level deduplication
        chunk_texts = (
            [row[5], f"[IT Act s.43A] {row[3]} Explanation sensitive personal data body corporate"]
            if row[2] == "43A"
            else [row[5]]
        )
        embs = embedder.encode(chunk_texts, normalize_embeddings=True)
        for c_idx, c_text in enumerate(chunk_texts):
            ccur = conn.execute(
                """
                INSERT INTO chunks (section_id, act_code, section_number, chunk_index, text, embedding)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (sec_id, row[1], row[2], c_idx, c_text, embs[c_idx].tobytes()),
            )
            cid = int(ccur.lastrowid)
            conn.execute(
                """
                INSERT INTO chunks_fts (chunk_id, section_id, act_code, section_number, title, text)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cid, sec_id, row[1], row[2], row[3], c_text),
            )
    conn.commit()

    cfg = AppConfig(
        llm=LLMConfig(extractive_answers=False),  # Existing tests isolate identifier validation with model doubles.
        auth=AuthConfig(enabled=False),
        corpus=CorpusConfig(dir=str(tmp_path / "corpus")),
        database=DatabaseConfig(path=str(db_path)),
        retrieval=RetrievalConfig(top_k_chunks=10, top_k_sections=5, min_dense_score=0.50, min_fused_score=0.018),
    )
    try:
        yield conn, cfg, embedder
    finally:
        conn.close()


def test_hybrid_retrieval_deduplicates_sections(seeded_db):
    conn, cfg, embedder = seeded_db
    res = retrieve_sections(
        conn,
        "What is the compensation for failing to protect sensitive personal data?",
        embedder,
        cfg,
    )
    assert not res.is_weak
    sec_keys = [(h.act_code, h.section_number) for h in res.hits]
    assert len(sec_keys) == len(set(sec_keys)), "Sections must be deduplicated"
    assert sec_keys[0] == ("IT Act", "43A")


def test_per_act_diversification_caps_each_act(seeded_db):
    conn, cfg, embedder = seeded_db
    div_cfg = AppConfig(
        database=cfg.database,
        retrieval=RetrievalConfig(
            top_k_chunks=10, top_k_per_act=1, top_k_sections=2, min_dense_score=0.50, min_fused_score=0.018
        ),
    )
    res = retrieve_sections(
        conn,
        "What is the compensation for failing to protect sensitive personal data?",
        embedder,
        div_cfg,
    )
    acts = [h.act_code for h in res.hits]
    assert acts.count("IT Act") <= 1
    assert acts.count("DPDP Act") <= 1
    assert len(res.hits) == 2


def test_citation_checker_rejects_fake_section(seeded_db):
    conn, _, _ = seeded_db
    bad = verify_citations(conn, "Under [IT Act s.999], penalties apply.")
    assert not bad.valid
    assert any("does not exist" in err for err in bad.errors)

    foreign = verify_citations(conn, "Under [IPC s.420], cheating is punished.")
    assert not foreign.valid

    missing = verify_citations(conn, "A body corporate must protect data.")
    assert not missing.valid

    good = verify_citations(conn, "A body corporate is liable for compensation [IT Act s.43A].")
    assert good.valid
    assert good.citations[0]["label"] == "[IT Act s.43A]"


def test_citation_checker_rejects_unretrieved_db_section(seeded_db):
    conn, cfg, embedder = seeded_db
    # Retrieve only IT Act s.43A (and not DPDP Act s.8) by constructing retrieved_sections with only s.43A
    res = retrieve_sections(
        conn,
        "What compensation applies when a body corporate fails to protect sensitive personal data?",
        embedder,
        cfg,
    )
    only_43a = [h for h in res.hits if h.act_code == "IT Act" and h.section_number == "43A"]
    assert len(only_43a) == 1

    # DPDP Act s.8 exists in the DB, but was NOT in retrieved_sections -> must be rejected
    unretrieved = verify_citations(
        conn,
        "Data fiduciaries must take security safeguards [DPDP Act s.8].",
        retrieved_sections=only_43a,
    )
    assert not unretrieved.valid
    assert any("was not in the retrieved context" in err for err in unretrieved.errors)

    # End-to-end: if LLM cites an unretrieved DB section (s.66F for a s.43A query), retry runs
    llm = SequenceMockLLM(
        [
            "This relates to cyber terrorism [IT Act s.66F].",
            "A body corporate is liable for damages under [IT Act s.43A].",
        ]
    )
    # Use a single-hit config so only 43A is in retrieved context
    narrow_cfg = AppConfig(
        llm=cfg.llm,
        database=cfg.database,
        retrieval=RetrievalConfig(top_k_chunks=10, top_k_sections=1, min_dense_score=0.50, min_fused_score=0.018),
    )
    qa_res = answer_question(
        conn,
        "What is the compensation for failing to protect sensitive personal data?",
        embedder,
        llm,
        narrow_cfg,
    )
    assert not qa_res.refused
    assert qa_res.retries_used == 1
    assert "was not in the retrieved context" in llm.calls[1][-1]["content"]
    assert qa_res.citations[0]["label"] == "[IT Act s.43A]"


def test_citation_checker_retries_once_and_succeeds(seeded_db):
    conn, cfg, embedder = seeded_db
    llm = SequenceMockLLM(
        [
            "Compensation is payable under [IT Act s.999].",
            "Compensation is payable by a negligent body corporate under [IT Act s.43A].",
        ]
    )
    res = answer_question(
        conn,
        "What compensation applies when a body corporate fails to protect sensitive personal data?",
        embedder,
        llm,
        cfg,
    )
    assert res.refused is False
    assert res.retries_used == 1
    assert len(llm.calls) == 2
    assert "does not exist" in llm.calls[1][-1]["content"]
    assert res.citations[0]["label"] == "[IT Act s.43A]"


def test_citation_checker_refuses_after_failed_retry(seeded_db):
    conn, cfg, embedder = seeded_db
    llm = SequenceMockLLM(
        [
            "According to [IT Act s.999], damages apply.",
            "Still citing fake [DPDP Act s.404].",
        ]
    )
    res = answer_question(
        conn,
        "What compensation applies when a body corporate fails to protect sensitive personal data?",
        embedder,
        llm,
        cfg,
    )
    assert res.refused is True
    assert res.retries_used == 1
    assert res.answer_text == REFUSAL_MESSAGE
    assert len(res.closest_sections) > 0


def test_off_topic_question_refuses_without_calling_llm(seeded_db):
    conn, cfg, embedder = seeded_db
    llm = SequenceMockLLM([])
    res = answer_question(
        conn,
        "How do you bake sourdough bread at home?",
        embedder,
        llm,
        cfg,
    )
    assert res.refused is True
    assert res.answer_text == REFUSAL_MESSAGE
    assert len(llm.calls) == 0
    assert len(res.closest_sections) > 0
    row = conn.execute("SELECT refused, answer_text FROM answers ORDER BY id DESC LIMIT 1").fetchone()
    assert row["refused"] == 1
    assert row["answer_text"] == REFUSAL_MESSAGE


def test_fastapi_page_and_mocked_qa_flow(seeded_db):
    _, cfg, embedder = seeded_db
    llm = SequenceMockLLM(
        ["A Data Fiduciary must implement reasonable security safeguards [DPDP Act s.8]."]
    )
    app = create_app(config=cfg, embedder=embedder, llm=llm)
    client = TestClient(app)

    home = client.get("/")
    assert home.status_code == 200
    assert "Ask a legal question" in home.text

    ok = client.post(
        "/ask",
        data={"question": "What security safeguards must a Data Fiduciary take for breach prevention?"},
    )
    assert ok.status_code == 200
    assert "Citation-checked Answer" in ok.text
    assert "[DPDP Act s.8]" in ok.text
    assert 'href="/library/DPDP%20Act/8"' in ok.text
    assert '<details id="sec-dpdp-act-8">' in ok.text

    refused = client.post(
        "/ask",
        data={"question": "What is the speed limit on national highways?"},
    )
    assert refused.status_code == 200
    assert REFUSAL_MESSAGE in refused.text
    assert "Closest Retrieved Sections" in refused.text


def test_llm_not_supported_refusal_path_and_closest_sections(seeded_db):
    conn, cfg, embedder = seeded_db
    # Query passes conservative retrieval floor, but LLM determines retrieved sections do not answer it
    llm = SequenceMockLLM(["NOT_SUPPORTED"])
    res = answer_question(
        conn,
        "What is the compensation under the SEBI Act for insider trading?",
        embedder,
        llm,
        cfg,
    )
    assert res.refused is True
    assert res.answer_text == REFUSAL_MESSAGE
    assert res.retries_used == 0
    assert len(llm.calls) == 1
    assert "NOT_SUPPORTED" in llm.calls[0][0]["content"]
    assert len(res.closest_sections) > 0
    row = conn.execute("SELECT refused, refusal_reason, answer_text FROM answers ORDER BY id DESC LIMIT 1").fetchone()
    assert row["refused"] == 1
    assert "NOT_SUPPORTED" in row["refusal_reason"]
    assert row["answer_text"] == REFUSAL_MESSAGE


def test_llm_not_supported_on_retry_refuses_with_closest_sections(seeded_db):
    conn, cfg, embedder = seeded_db
    llm = SequenceMockLLM(["This relates to [IT Act s.999].", "NOT_SUPPORTED"])
    res = answer_question(
        conn,
        "What compensation applies when a body corporate fails to protect sensitive personal data?",
        embedder,
        llm,
        cfg,
    )
    assert res.refused is True
    assert res.retries_used == 1
    assert res.answer_text == REFUSAL_MESSAGE
    assert len(res.closest_sections) > 0


def test_fastapi_not_supported_renders_refusal_and_closest_sections(seeded_db):
    _, cfg, embedder = seeded_db
    llm = SequenceMockLLM(["NOT_SUPPORTED"])
    app = create_app(config=cfg, embedder=embedder, llm=llm)
    client = TestClient(app)

    resp = client.post(
        "/ask",
        data={"question": "What compensation applies under SEBI rules?"},
    )
    assert resp.status_code == 200
    assert REFUSAL_MESSAGE in resp.text
    assert "Closest Retrieved Sections" in resp.text


def test_section_66a_shreya_singhal_note_shown_when_retrieved_or_cited(seeded_db):
    _, cfg, embedder = seeded_db
    llm = SequenceMockLLM(
        ["Section 66A addressed sending offensive messages [IT Act s.66A]."]
    )
    app = create_app(config=cfg, embedder=embedder, llm=llm)
    client = TestClient(app)

    resp = client.post(
        "/ask",
        data={"question": "What does IT Act 66a say about offensive messages?"},
    )
    assert resp.status_code == 200
    assert "Struck down by the Supreme Court in Shreya Singhal v. Union of India (2015)" in resp.text
    assert 'href="#sec-it-act-66a"' in resp.text
    assert '<details id="sec-it-act-66a">' in resp.text


def test_tolerant_refusal_and_prompt_rule_placement(seeded_db):
    conn, cfg, embedder = seeded_db
    for variant in [
        "NOT_SUPPORTED",
        "  not_supported. ",
        '"NOT_SUPPORTED"',
        "**not_supported**",
        "NOT_SUPPORTED: outside corpus",
    ]:
        assert _is_llm_refusal(variant), f"Expected refusal for {variant!r}"
    assert not _is_llm_refusal("Compensation is payable [IT Act s.43A].")

    llm = SequenceMockLLM(['  "not_supported."  '])
    res = answer_question(
        conn,
        "What compensation applies under SEBI rules?",
        embedder,
        llm,
        cfg,
    )
    assert res.refused is True
    assert res.answer_text == REFUSAL_MESSAGE
    sys_msg, usr_msg = llm.calls[0][0]["content"], llm.calls[0][1]["content"]
    assert "NOT_SUPPORTED" in sys_msg.splitlines()[0]
    assert usr_msg.rstrip().endswith("NOT_SUPPORTED")


def test_prompt_token_guard_truncates_long_sections(seeded_db):
    conn, cfg, embedder = seeded_db
    res = retrieve_sections(
        conn,
        "What is the compensation for failing to protect sensitive personal data?",
        embedder,
        cfg,
    )
    long_hit = res.hits[0]
    long_hit.text = "43A. Compensation for failure to protect data\n" + ("A" * 5000)
    long_hit.matched_chunk = ""

    msgs, tokens, truncated = _build_messages(
        "Test question?",
        [long_hit],
        max_prompt_tokens=1400,
        max_section_chars=400,
        extractive_answers=False,
    )
    assert truncated is True
    assert tokens < 1400
    assert "43A. Compensation for failure to protect data" in msgs[1]["content"]
    assert "...[truncated]" in msgs[1]["content"]


def test_cross_reference_expansion_adds_schedule_and_referenced_section(seeded_db):
    conn, cfg, embedder = seeded_db
    doc_dpdp = int(conn.execute("SELECT id FROM documents WHERE act_code='DPDP Act'").fetchone()["id"])
    # Insert DPDP Act s.33 (referencing "the Schedule" and "section 8") and DPDP Act Schedule
    conn.execute(
        """
        INSERT INTO sections (document_id, act_code, section_number, title, chapter, text, is_omitted, is_schedule, sort_order)
        VALUES (?, 'DPDP Act', '33', 'Penalties', 'CHAPTER VIII', ?, 0, 0, 10)
        """,
        (doc_dpdp, "33. Penalties\nThe Board may impose monetary penalty as specified in the Schedule."),
    )
    conn.execute(
        """
        INSERT INTO sections (document_id, act_code, section_number, title, chapter, text, is_omitted, is_schedule, sort_order)
        VALUES (?, 'DPDP Act', 'Schedule', 'THE SCHEDULE', NULL, ?, 0, 1, 11)
        """,
        (doc_dpdp, "THE SCHEDULE\n1. Breach of section 8(5) — Penalty: May extend to two hundred and fifty crore rupees."),
    )
    conn.commit()

    # Build a synthetic initial hit containing only DPDP Act s.33
    row = conn.execute("SELECT * FROM sections WHERE act_code='DPDP Act' AND section_number='33'").fetchone()
    from app.retrieval import RetrievedSection
    seed_hit = RetrievedSection(
        section_id=int(row["id"]),
        act_code="DPDP Act",
        section_number="33",
        title=str(row["title"]),
        chapter=row["chapter"],
        text=str(row["text"]),
        is_omitted=False,
        is_schedule=False,
        dense_score=0.65,
        fused_score=0.025,
        bm25_rank=5,
        dense_rank=5,
        matched_chunk=str(row["text"]),
    )
    expanded = expand_cross_references(conn, [seed_hit], max_sections=5)
    keys = [(h.act_code, h.section_number) for h in expanded]
    assert ("DPDP Act", "Schedule") in keys
    assert ("DPDP Act", "8") in keys
    sched_hit = next(h for h in expanded if h.section_number == "Schedule")
    assert sched_hit.expanded_from == "DPDP Act s.33"


def test_context_excerpt_keeps_matching_later_subsection(seeded_db):
    conn, cfg, embedder = seeded_db
    result = retrieve_sections(conn, "compensation sensitive personal data", embedder, cfg)
    hit = result.hits[0]
    hit.text = "43A. Compensation\n(1) " + ("Preliminary material. " * 300) + "\n(2) A later clause supplies the requested remedy."
    hit.matched_chunk = "IT Act s.43A Compensation.\n(2) A later clause supplies the requested remedy."
    messages, tokens, truncated = _build_messages("What remedy?", [hit], max_prompt_tokens=1400, max_section_chars=500)
    assert truncated
    assert "A later clause supplies the requested remedy." in messages[1]["content"]
    assert tokens <= 1400


def test_rule_citation_cannot_be_mislabeled_as_act_section(seeded_db):
    conn, _, _ = seeded_db
    bad = verify_citations(conn, "Wrong label [IT Act r.43A].")
    assert not bad.valid
    assert any("Use s." in error for error in bad.errors)


def test_bare_citation_is_retried_then_refused(seeded_db):
    conn, cfg, embedder = seeded_db
    llm = SequenceMockLLM(["[IT Act s.43A]", "NOT_SUPPORTED"])
    response = answer_question(conn, "compensation sensitive personal data", embedder, llm, cfg)
    assert response.refused
    assert response.retries_used == 1
    assert "citation alone" in llm.calls[1][-1]["content"]


def test_reranking_preserves_floor_and_document_caps(seeded_db, monkeypatch):
    conn, cfg, embedder = seeded_db
    calls = []
    class Ranker:
        def predict(self, pairs, show_progress_bar=False):
            calls.append(pairs)
            return np.arange(len(pairs), dtype=np.float32)
    monkeypatch.setattr("app.retrieval.load_reranker", lambda _: Ranker())
    enabled = replace(cfg, reranker=RerankerConfig(enabled=True))
    baseline = retrieve_sections(conn, "compensation sensitive personal data", embedder, cfg)
    ranked = retrieve_sections(conn, "compensation sensitive personal data", embedder, enabled)
    assert calls
    assert ranked.is_weak == baseline.is_weak
    assert ranked.max_dense_score == baseline.max_dense_score
    assert ranked.max_fused_score == baseline.max_fused_score
    assert len({h.section_id for h in ranked.hits}) == len(ranked.hits)
    calls.clear()
    refused = retrieve_sections(conn, "bake sourdough bread", embedder, enabled)
    assert refused.is_weak
    assert not calls  # No reranker download or inference for an already weak query.
