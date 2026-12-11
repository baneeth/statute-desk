"""Hybrid retrieval: SQLite FTS5 (BM25) + BAAI/bge-small-en-v1.5 dense search with RRF and section deduplication."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from typing import Protocol
from functools import lru_cache

import numpy as np

from app.config import AppConfig, PROJECT_ROOT

BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

# Search vocabulary only: these add no legal propositions, amounts, or expected citations.
_QUERY_EQUIVALENTS = (
    (r"\bdata\s+leaks?\b", "personal data breach"),
    (r"\bfines?\b", "monetary penalty"),
    (r"\bprivacy\s+law\b", "personal data protection"),
    (r"\bget\s+money\b", "damages compensation"),
    (r"\bdelete\b", "erasure"),
    (r"\bfix\b", "correction"),
    (r"\bpersonal\s+info\b", "personal data"),
)


def expand_retrieval_query(question: str) -> str:
    terms = [term for pattern, term in _QUERY_EQUIVALENTS if re.search(pattern, question, re.I)]
    return question + ("\nStatutory search terms: " + "; ".join(terms) if terms else "")

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "has", "have", "how", "i", "if", "in", "into", "is",
        "it", "its", "may", "not", "of", "on", "or", "shall", "should", "such",
        "that", "the", "their", "this", "to", "under", "what", "when", "where",
        "which", "who", "will", "with",
    }
)


class EmbedderProtocol(Protocol):
    """Minimal embedding interface so tests can inject a lightweight fake."""

    def encode(
        self,
        sentences: list[str],
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ) -> np.ndarray: ...


@dataclass
class RetrievedSection:
    """Section-level hybrid retrieval result with diagnostic scores."""

    section_id: int
    act_code: str
    section_number: str
    title: str
    chapter: str | None
    text: str
    is_omitted: bool
    is_schedule: bool
    dense_score: float
    fused_score: float
    bm25_rank: int | None
    dense_rank: int | None
    matched_chunk: str
    expanded_from: str | None = None


@dataclass
class RetrievalResult:
    """Aggregated retrieval output including refusal-threshold signals."""

    query: str
    hits: list[RetrievedSection]
    max_dense_score: float
    max_fused_score: float
    is_weak: bool


def load_embedder(model_name: str) -> EmbedderProtocol:
    """Load SentenceTransformer from local cache first to avoid offline hub timeouts."""
    from sentence_transformers import SentenceTransformer

    bundled = PROJECT_ROOT / "models" / model_name.replace("/", "--")
    if bundled.is_dir():
        return SentenceTransformer(str(bundled), local_files_only=True)

    try:
        return SentenceTransformer(model_name, local_files_only=True)
    except Exception:
        return SentenceTransformer(model_name)


@lru_cache(maxsize=2)
def load_reranker(model_name: str):
    """Cache the local relevance model; a release can bundle its exact downloaded weights."""
    from sentence_transformers import CrossEncoder
    bundled = PROJECT_ROOT / "models" / model_name.replace("/", "--")
    if bundled.is_dir():
        return CrossEncoder(str(bundled), local_files_only=True)
    try:
        return CrossEncoder(model_name, local_files_only=True)
    except OSError:
        return CrossEncoder(model_name)


def build_fts_query(question: str) -> str:
    """Convert a natural-language question into a safe FTS5 OR query."""
    tokens = re.findall(r"[A-Za-z0-9]+", question)
    terms = [t for t in tokens if t.lower() not in _STOPWORDS and (len(t) > 1 or t.isdigit())]
    if not terms:
        terms = [t for t in tokens if t]
    # Deduplicate preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for term in terms:
        low = term.lower()
        if low not in seen:
            seen.add(low)
            unique.append(f'"{term}"')
    return " OR ".join(unique)


def _search_fts5(
    conn: sqlite3.Connection, question: str, limit: int
) -> list[tuple[int, int, float]]:
    """Return [(chunk_id, section_id, bm25_score)] ordered best-first."""
    fts_expr = build_fts_query(question)
    if not fts_expr:
        return []
    rows = conn.execute(
        """
        SELECT chunk_id, section_id, bm25(chunks_fts) AS score
        FROM chunks_fts
        WHERE chunks_fts MATCH ?
        ORDER BY score ASC
        LIMIT ?
        """,
        (fts_expr, limit),
    ).fetchall()
    return [(int(r["chunk_id"]), int(r["section_id"]), float(r["score"])) for r in rows]


def _search_dense(
    conn: sqlite3.Connection, query_vec: np.ndarray
) -> list[tuple[int, int, str, str, float]]:
    """Score every chunk embedding with cosine similarity and return sorted descending."""
    rows = conn.execute(
        "SELECT id, section_id, act_code, text, embedding FROM chunks"
    ).fetchall()
    if not rows:
        return []

    matrix = np.vstack(
        [np.frombuffer(r["embedding"], dtype=np.float32) for r in rows]
    )
    scores = matrix @ query_vec.astype(np.float32)
    order = np.argsort(-scores)
    return [
        (
            int(rows[i]["id"]),
            int(rows[i]["section_id"]),
            str(rows[i]["act_code"]),
            str(rows[i]["text"]),
            float(scores[i]),
        )
        for i in order
    ]


def retrieve_sections(
    conn: sqlite3.Connection,
    question: str,
    embedder: EmbedderProtocol,
    config: AppConfig,
    rrf_k: int = 60,
) -> RetrievalResult:
    """Run hybrid BM25 + dense retrieval, fuse with RRF, diversify per Act, and deduplicate by section."""
    q_clean = question.strip()
    if not q_clean:
        return RetrievalResult(
            query=question, hits=[], max_dense_score=0.0, max_fused_score=0.0, is_weak=True
        )

    search_query = expand_retrieval_query(q_clean)
    dense_query = f"{BGE_QUERY_INSTRUCTION}{search_query}"
    q_vec = np.asarray(
        embedder.encode([dense_query], normalize_embeddings=True, show_progress_bar=False),
        dtype=np.float32,
    )[0]

    top_k_chunks = config.retrieval.top_k_chunks
    # Search a wider pool for BM25 so each Act has candidates even when one Act dominates top-K
    bm25_pool = max(top_k_chunks * 3, 60)
    bm25_hits = _search_fts5(conn, search_query, limit=bm25_pool)
    dense_all = _search_dense(conn, q_vec)

    if not dense_all:
        return RetrievalResult(
            query=question, hits=[], max_dense_score=0.0, max_fused_score=0.0, is_weak=True
        )

    bm25_rank_by_chunk: dict[int, int] = {
        chunk_id: rank for rank, (chunk_id, _, _) in enumerate(bm25_hits, 1)
    }
    dense_rank_by_chunk: dict[int, int] = {}
    dense_score_by_chunk: dict[int, float] = {}
    chunk_text_by_id: dict[int, str] = {}
    section_by_chunk: dict[int, int] = {}
    act_by_section: dict[int, str] = {}

    for rank, (chunk_id, sec_id, act_code, c_text, d_score) in enumerate(dense_all, 1):
        dense_score_by_chunk[chunk_id] = d_score
        chunk_text_by_id[chunk_id] = c_text
        section_by_chunk[chunk_id] = sec_id
        act_by_section[sec_id] = act_code
        if rank <= top_k_chunks:
            dense_rank_by_chunk[chunk_id] = rank

    # Compute RRF per candidate chunk; include top-K dense per Act as fallback so both Acts are represented
    candidate_chunk_ids = set(
        cid for cid, r in bm25_rank_by_chunk.items() if r <= top_k_chunks
    ) | set(dense_rank_by_chunk)

    per_act_dense_added: dict[str, set[int]] = {}
    for chunk_id, sec_id, act_code, _, _ in dense_all:
        seen_secs = per_act_dense_added.setdefault(act_code, set())
        if len(seen_secs) < config.retrieval.top_k_per_act:
            candidate_chunk_ids.add(chunk_id)
            seen_secs.add(sec_id)
    for chunk_id, sec_id, _ in bm25_hits:
        act_code = act_by_section.get(sec_id, "")
        seen_secs = per_act_dense_added.setdefault(act_code, set())
        if len(seen_secs) < config.retrieval.top_k_per_act * 2:
            candidate_chunk_ids.add(chunk_id)
            seen_secs.add(sec_id)

    best_per_section: dict[int, dict[str, object]] = {}

    for cid in candidate_chunk_ids:
        sec_id = section_by_chunk[cid]
        r_bm25 = bm25_rank_by_chunk.get(cid)
        r_dense = dense_rank_by_chunk.get(cid)
        rrf = (1.0 / (rrf_k + r_bm25) if r_bm25 is not None else 0.0) + (
            1.0 / (rrf_k + r_dense) if r_dense is not None else 0.0
        )
        d_score = dense_score_by_chunk[cid]

        prev = best_per_section.get(sec_id)
        if prev is None or rrf > float(prev["fused_score"]) or (
            rrf == float(prev["fused_score"]) and d_score > float(prev["dense_score"])
        ):
            best_per_section[sec_id] = {
                "act_code": act_by_section[sec_id],
                "fused_score": rrf,
                "dense_score": d_score,
                "bm25_rank": r_bm25,
                "dense_rank": r_dense,
                "matched_chunk": chunk_text_by_id[cid],
            }

    # Ensure each section reports its true peak dense score across its chunks
    for _, sec_id, _, _, d_score in dense_all:
        if sec_id in best_per_section and d_score > float(best_per_section[sec_id]["dense_score"]):
            best_per_section[sec_id]["dense_score"] = d_score

    # Per-Act diversification: take top_k_per_act sections from each Act by fused_score, then merge
    by_act: dict[str, list[tuple[int, dict[str, object]]]] = {}
    for sec_id, info in best_per_section.items():
        by_act.setdefault(str(info["act_code"]), []).append((sec_id, info))

    diversified: list[tuple[int, dict[str, object]]] = []
    for act_items in by_act.values():
        act_items.sort(
            key=lambda item: (float(item[1]["fused_score"]), float(item[1]["dense_score"])),
            reverse=True,
        )
        diversified.extend(act_items[: config.retrieval.top_k_per_act])

    ranked_pool = sorted(
        diversified,
        key=lambda item: (float(item[1]["fused_score"]), float(item[1]["dense_score"])),
        reverse=True,
    )
    ordered = ranked_pool[: config.retrieval.top_k_sections]
    # Keep the existing confidence floor independent of relevance reordering.
    floor_dense = max((float(info["dense_score"]) for _, info in ordered), default=0.0)
    floor_fused = max((float(info["fused_score"]) for _, info in ordered), default=0.0)
    floor_weak = not ordered or floor_dense < config.retrieval.min_dense_score or floor_fused < config.retrieval.min_fused_score
    if config.reranker.enabled and not floor_weak:
        pairs = []
        for sec_id, info in ranked_pool:
            row = conn.execute("SELECT s.title,d.act_title FROM sections s JOIN documents d ON d.id=s.document_id WHERE s.id=?", (sec_id,)).fetchone()
            pairs.append((search_query, f"{row['act_title']}\n{row['title']}\n{info['matched_chunk']}"))
        scores = load_reranker(config.reranker.model_name).predict(pairs, show_progress_bar=False)
        ranked_pool = [item for _, item in sorted(zip(scores, ranked_pool), key=lambda pair: float(pair[0]), reverse=True)]
        ordered = ranked_pool[: config.retrieval.top_k_sections]

    hits: list[RetrievedSection] = []
    for sec_id, info in ordered:
        row = conn.execute(
            """
            SELECT id, act_code, section_number, title, chapter, text, is_omitted, is_schedule
            FROM sections
            WHERE id = ?
            """,
            (sec_id,),
        ).fetchone()
        if not row:
            continue
        hits.append(
            RetrievedSection(
                section_id=int(row["id"]),
                act_code=str(row["act_code"]),
                section_number=str(row["section_number"]),
                title=str(row["title"]),
                chapter=row["chapter"],
                text=str(row["text"]),
                is_omitted=bool(row["is_omitted"]),
                is_schedule=bool(row["is_schedule"]),
                dense_score=float(info["dense_score"]),
                fused_score=float(info["fused_score"]),
                bm25_rank=info["bm25_rank"],  # type: ignore[arg-type]
                dense_rank=info["dense_rank"],  # type: ignore[arg-type]
                matched_chunk=str(info["matched_chunk"]),
            )
        )

    max_dense = floor_dense
    max_fused = floor_fused
    is_weak = floor_weak

    if not is_weak:
        hits = expand_cross_references(
            conn,
            hits,
            max_sections=config.retrieval.max_context_sections,
        )
        # Reuse the already-scored chunks for newly expanded provisions, so prompt shortening
        # preserves the relevant subsection rather than only the start of the provision.
        by_id = {h.section_id: h for h in hits if not h.matched_chunk}
        for _, sec_id, _, chunk_text, _ in dense_all:
            if sec_id in by_id:
                by_id.pop(sec_id).matched_chunk = chunk_text

    return RetrievalResult(
        query=question,
        hits=hits,
        max_dense_score=max_dense,
        max_fused_score=max_fused,
        is_weak=is_weak,
    )


_IT_SCHED_REF_RE = re.compile(r"\b(First|Second|Third|Fourth)\s+Schedule\b", re.IGNORECASE)
_DPDP_SCHED_REF_RE = re.compile(
    r"(?<!Seventh\s)(?<!Eighth\s)(?<!Ninth\s)\bthe\s+Schedule\b", re.IGNORECASE
)
_SECTION_REF_RE = re.compile(
    r"\bsections?\s+(\d+[A-Za-z]?(?:\s*,\s*\d+[A-Za-z]?)*(?:\s+(?:and|or)\s+\d+[A-Za-z]?)?)"
    r"(?!\s+of\s+the\s+[A-Z])",
    re.IGNORECASE,
)
_ORDINAL_TO_SCHED = {
    "first": "Schedule 1",
    "second": "Schedule 2",
    "third": "Schedule 3",
    "fourth": "Schedule 4",
    "fifth": "Schedule 5",
    "sixth": "Schedule 6",
    "seventh": "Schedule 7",
}


def _extract_referenced_targets(act_code: str, text: str) -> list[str]:
    """Extract intra-Act section numbers and Schedules referenced in statutory text."""
    targets: list[str] = []
    if act_code.endswith("Rules"):
        for m in re.finditer(r"\b(First|Second|Third|Fourth|Fifth|Sixth|Seventh)\s+Schedule\b", text, re.I):
            target = _ORDINAL_TO_SCHED[m.group(1).lower()]
            if target not in targets:
                targets.append(target)
        if act_code == "IT Rules" and re.search(r"\bthe Schedule\b", text, re.I):
            targets.append("Schedule")
        for m in re.finditer(r"\brules?\s+(\d+[A-Z]?)\b", text, re.I):
            if m.group(1).upper() not in targets:
                targets.append(m.group(1).upper())
        return targets
    if act_code == "DPDP Act" and _DPDP_SCHED_REF_RE.search(text):
        targets.append("Schedule")
    elif act_code == "IT Act":
        for m in _IT_SCHED_REF_RE.finditer(text):
            sched = _ORDINAL_TO_SCHED.get(m.group(1).lower())
            if sched and sched not in targets:
                targets.append(sched)

    for m in _SECTION_REF_RE.finditer(text):
        for num in re.findall(r"\d+[A-Za-z]?", m.group(1)):
            norm = num.upper() if re.match(r"^\d+[a-z]$", num) else num
            if norm not in targets:
                targets.append(norm)
    return targets


def expand_cross_references(
    conn: sqlite3.Connection,
    hits: list[RetrievedSection],
    max_sections: int = 10,
) -> list[RetrievedSection]:
    """Append corpus Schedules and sections referenced by retrieved hits up to max_sections."""
    if len(hits) >= max_sections:
        return hits

    expanded = list(hits)
    present = {(h.act_code.upper(), h.section_number.upper()) for h in expanded}

    def _try_add(act_code: str, target_num: str, source_label: str) -> bool:
        key = (act_code.upper(), target_num.upper())
        if key in present:
            return False
        row = conn.execute(
            """
            SELECT id, act_code, section_number, title, chapter, text, is_omitted, is_schedule
            FROM sections
            WHERE UPPER(act_code) = UPPER(?) AND UPPER(section_number) = UPPER(?)
            """,
            (act_code, target_num),
        ).fetchone()
        if not row:
            return False
        present.add((str(row["act_code"]).upper(), str(row["section_number"]).upper()))
        expanded.append(
            RetrievedSection(
                section_id=int(row["id"]),
                act_code=str(row["act_code"]),
                section_number=str(row["section_number"]),
                title=str(row["title"]),
                chapter=row["chapter"],
                text=str(row["text"]),
                is_omitted=bool(row["is_omitted"]),
                is_schedule=bool(row["is_schedule"]),
                dense_score=0.0,
                fused_score=0.0,
                bm25_rank=None,
                dense_rank=None,
                matched_chunk="",
                expanded_from=source_label,
            )
        )
        return True

    per_hit_refs: list[tuple[str, str, list[str]]] = []
    for hit in hits:
        source_label = (
            f"{hit.act_code} {hit.section_number}"
            if hit.is_schedule
            else f"{hit.act_code} s.{hit.section_number}"
        )
        refs = _extract_referenced_targets(hit.act_code, hit.text)
        per_hit_refs.append((hit.act_code, source_label, refs))

    # Pass 1: Prioritize Schedule cross-references (e.g. DPDP s.33 -> Schedule)
    for act_code, source_label, refs in per_hit_refs:
        for target_num in refs:
            if len(expanded) >= max_sections:
                return expanded
            if target_num.startswith("Schedule"):
                _try_add(act_code, target_num, source_label)

    # Pass 2: Round-robin section cross-references so one exemption list doesn't starve other hits
    queues = [(act_code, source_label, [r for r in refs if not r.startswith("Schedule")]) for act_code, source_label, refs in per_hit_refs]
    progressed = True
    while len(expanded) < max_sections and progressed:
        progressed = False
        for act_code, source_label, sec_refs in queues:
            while sec_refs:
                target_num = sec_refs.pop(0)
                if _try_add(act_code, target_num, source_label):
                    progressed = True
                    break
            if len(expanded) >= max_sections:
                break
    # Follow newly added sources as well (for example s.33 -> Schedule -> s.8).
    cursor = len(hits)
    while cursor < len(expanded) and len(expanded) < max_sections:
        source = expanded[cursor]
        label = f"{source.act_code} {source.section_number}" if source.is_schedule else f"{source.act_code} s.{source.section_number}"
        refs = _extract_referenced_targets(source.act_code, source.text)
        for target in sorted(refs, key=lambda value: not value.startswith("Schedule")):
            if len(expanded) >= max_sections:
                break
            _try_add(source.act_code, target, label)
        cursor += 1
    return expanded
