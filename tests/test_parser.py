"""Parser tests for IT Act 2000 and DPDP Act 2023."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.parser import parse_corpus

CORPUS_DIR = Path(__file__).resolve().parent.parent / "corpus"


@pytest.fixture(scope="module")
def parsed_by_act():
    docs = parse_corpus(CORPUS_DIR)
    by_act = {}
    for doc in docs:
        if doc.act_code.endswith("Act"):
            by_act[doc.act_code] = {sec.section_number: sec for sec in doc.sections}
    return by_act


def test_known_sections_exist(parsed_by_act):
    it = parsed_by_act["IT Act"]
    dpdp = parsed_by_act["DPDP Act"]

    for sec_num in ["1", "2", "43", "43A", "66", "66A", "66F", "69A", "79", "90", "Schedule 1"]:
        assert sec_num in it, f"Missing IT Act section {sec_num}"

    for sec_num in ["1", "2", "4", "6", "8", "17", "33", "44", "Schedule"]:
        assert sec_num in dpdp, f"Missing DPDP Act section {sec_num}"


def test_it_act_43a_and_66f_parse_correctly(parsed_by_act):
    it = parsed_by_act["IT Act"]

    sec_43a = it["43A"]
    assert sec_43a.title == "Compensation for failure to protect data"
    assert not sec_43a.is_omitted
    assert "sensitive personal data or information" in sec_43a.text
    assert "Explanation." in sec_43a.text
    assert "(i)" in sec_43a.text and "(iii)" in sec_43a.text
    assert "Subs. by" not in sec_43a.text

    sec_66f = it["66F"]
    assert sec_66f.title == "Punishment for cyber terrorism"
    assert not sec_66f.is_omitted
    assert "(1)" in sec_66f.text and "(2)" in sec_66f.text
    assert "imprisonment for life" in sec_66f.text


def test_it_act_omitted_stubs_flagged(parsed_by_act):
    it = parsed_by_act["IT Act"]
    for omitted_num in ["20", "49", "50", "52A", "56", "91", "94", "Schedule 3", "Schedule 4"]:
        sec = it[omitted_num]
        assert sec.is_omitted is True, f"IT Act {omitted_num} should be flagged omitted"
        assert "Omitted by" in sec.text


def test_it_act_no_chapter_leak_or_truncated_titles(parsed_by_act):
    it = parsed_by_act["IT Act"]
    sec_69a = it["69A"]
    assert sec_69a.title == (
        "Power to issue directions for blocking for public access of any information "
        "through any computer resource"
    )
    sec_79 = it["79"]
    assert "CHAPTER XIIA" not in sec_79.text
    assert it["79A"].chapter == "CHAPTER XIIA: EXAMINER OF ELECTRONIC EVIDENCE"


def test_dpdp_s8_title_and_subclauses(parsed_by_act):
    dpdp = parsed_by_act["DPDP Act"]
    sec_8 = dpdp["8"]
    assert sec_8.title == "General obligations of Data Fiduciary"
    assert "(5)" in sec_8.text
    assert "(11)" in sec_8.text
    assert "Illustrations." in sec_8.text


def test_no_stray_brackets_in_text_or_chapter_labels(parsed_by_act):
    for act_code, sections in parsed_by_act.items():
        for sec_num, sec in sections.items():
            assert "[" not in sec.text and "]" not in sec.text, (
                f"Stray bracket found in {act_code} s.{sec_num} text"
            )
            assert "[" not in sec.title and "]" not in sec.title, (
                f"Stray bracket found in {act_code} s.{sec_num} title"
            )
            if sec.chapter:
                assert "[" not in sec.chapter and "]" not in sec.chapter, (
                    f"Stray bracket found in {act_code} s.{sec_num} chapter: {sec.chapter!r}"
                )
