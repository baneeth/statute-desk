"""Ingest script: parses corpus PDFs, embeds chunks locally, populates SQLite+FTS5, and prints audit stats."""

from __future__ import annotations

import os
import re
from pathlib import Path

import numpy as np

from app.config import AppConfig, load_config
from app.db import get_connection, init_db, reset_corpus_tables
from app.parser import ParsedDocument, chunk_section, parse_corpus
from app.retrieval import EmbedderProtocol, load_embedder


def _find_missing_sequence(section_numbers: list[str]) -> list[int]:
    """Return any missing integer numbers in 1..max_base for non-schedule sections."""
    base_ints: set[int] = set()
    for num in section_numbers:
        m = re.match(r"^(\d+)[A-Z]?$", num)
        if m:
            base_ints.add(int(m.group(1)))
    if not base_ints:
        return []
    return [n for n in range(1, max(base_ints) + 1) if n not in base_ints]


def ingest_corpus(
    config: AppConfig | None = None,
    embedder: EmbedderProtocol | None = None,
) -> dict[str, object]:
    """Parse PDFs, compute BAAI/bge-small-en-v1.5 embeddings, populate SQLite, and return audit report."""
    cfg = config or load_config()
    corpus_dir = cfg.resolve_path(cfg.corpus.dir)
    db_path = cfg.resolve_path(cfg.database.path)

    parsed_docs: list[ParsedDocument] = parse_corpus(corpus_dir)
    if not parsed_docs:
        raise FileNotFoundError(f"No recognized Act PDFs found in {corpus_dir}")

    model = embedder or load_embedder(cfg.embedding.model_name)

    conn = get_connection(db_path)
    init_db(conn)
    reset_corpus_tables(conn)

    report_acts: list[dict[str, object]] = []
    all_sections_for_len: list[tuple[str, str, str, int]] = []

    try:
        for pdoc in parsed_docs:
            cur = conn.execute(
                "INSERT INTO documents (act_code, act_title, source_file) VALUES (?, ?, ?)",
                (pdoc.act_code, pdoc.act_title, pdoc.source_file),
            )
            doc_id = int(cur.lastrowid)

            all_chunk_texts: list[str] = []
            chunk_meta: list[tuple[int, str, str, str, int, str]] = []

            for sec in pdoc.sections:
                scur = conn.execute(
                    """
                    INSERT INTO sections (
                        document_id, act_code, section_number, title, chapter,
                        text, is_omitted, is_schedule, sort_order
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc_id,
                        sec.act_code,
                        sec.section_number,
                        sec.title,
                        sec.chapter,
                        sec.text,
                        1 if sec.is_omitted else 0,
                        1 if sec.is_schedule else 0,
                        sec.sort_order,
                    ),
                )
                sec_id = int(scur.lastrowid)
                all_sections_for_len.append(
                    (sec.act_code, sec.section_number, sec.title, len(sec.text))
                )

                for c_idx, c_text in enumerate(chunk_section(sec)):
                    all_chunk_texts.append(c_text)
                    chunk_meta.append(
                        (sec_id, sec.act_code, sec.section_number, sec.title, c_idx, c_text)
                    )

            embeddings = model.encode(
                all_chunk_texts,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            embeddings = np.asarray(embeddings, dtype=np.float32)

            for idx, (sec_id, act_code, sec_num, sec_title, c_idx, c_text) in enumerate(chunk_meta):
                emb_bytes = embeddings[idx].tobytes()
                ccur = conn.execute(
                    """
                    INSERT INTO chunks (section_id, act_code, section_number, chunk_index, text, embedding)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (sec_id, act_code, sec_num, c_idx, c_text, emb_bytes),
                )
                chunk_id = int(ccur.lastrowid)
                conn.execute(
                    """
                    INSERT INTO chunks_fts (chunk_id, section_id, act_code, section_number, title, text)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (chunk_id, sec_id, act_code, sec_num, sec_title, c_text),
                )

            non_sched = [s for s in pdoc.sections if not s.is_schedule]
            omitted = [s.section_number for s in pdoc.sections if s.is_omitted]
            scheds = [s.section_number for s in pdoc.sections if s.is_schedule]
            missing = _find_missing_sequence([s.section_number for s in non_sched])

            report_acts.append(
                {
                    "act_code": pdoc.act_code,
                    "source_file": pdoc.source_file,
                    "total_entries": len(pdoc.sections),
                    "statutory_sections": len(non_sched),
                    "schedules": scheds,
                    "omitted": omitted,
                    "missing_from_sequence": missing,
                    "chunk_count": len(chunk_meta),
                }
            )

        conn.commit()
    finally:
        conn.close()

    longest = sorted(all_sections_for_len, key=lambda x: x[3], reverse=True)[:5]
    return {"acts": report_acts, "longest_5": longest, "db_path": str(db_path)}


def print_ingest_report(report: dict[str, object]) -> None:
    """Print section counts, 5 longest sections, and missing sequence numbers."""
    print("=== INGEST AUDIT REPORT ===")
    print(f"Database: {report['db_path']}")
    for act in report["acts"]:  # type: ignore[attr-defined]
        print(
            f"\n[{act['act_code']}] ({act['source_file']})\n"
            f"  Total DB rows (sections + schedules): {act['total_entries']}\n"
            f"  Statutory sections: {act['statutory_sections']}\n"
            f"  Schedules: {act['schedules']}\n"
            f"  Omitted/repealed stubs ({len(act['omitted'])}): {act['omitted']}\n"
            f"  Missing integer numbers in sequence: {act['missing_from_sequence']}\n"
            f"  Chunks embedded & indexed: {act['chunk_count']}"
        )

    print("\n5 Longest Sections (by character count):")
    for idx, (act_code, sec_num, title, char_len) in enumerate(report["longest_5"], 1):  # type: ignore[arg-type]
        print(f"  {idx}. [{act_code} s.{sec_num}] {title} — {char_len} chars")


if __name__ == "__main__":
    # Optional Windows CA bundle support when downloading HF models on first run
    bundle = Path(
        os.environ.get("SSL_CERT_FILE", "")
    )
    if not bundle.exists():
        default_bundle = Path(__file__).resolve().parent.parent / "win_ca_bundle.pem"
        if default_bundle.exists():
            os.environ["SSL_CERT_FILE"] = str(default_bundle)
            os.environ["REQUESTS_CA_BUNDLE"] = str(default_bundle)

    audit = ingest_corpus()
    print_ingest_report(audit)
