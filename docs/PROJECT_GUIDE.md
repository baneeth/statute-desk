# Statute Desk: complete technical guide

## Problem and boundaries

Law-firm associates need repeatable research from held statutory sources. A plausible invented section is unacceptable. The application retrieves provisions, exposes exact text, gives cited source excerpts or refuses, and saves the research per matter. It covers the loaded IT Act, DPDP Act and related rules. Case-law research, public legal advice and unrelated laws are outside scope. A separate inherited section 66A status annotation is visibly distinguished from statutory text.

## Stack and repository

Python 3.11, FastAPI, server-rendered Jinja2, SQLite with FTS5, NumPy, local Sentence Transformers BGE embeddings, an optional MiniLM cross-encoder reranker, PyMuPDF and an OpenAI-compatible endpoint. The configured local model is Ollama Qwen 2.5 7B through the custom `qwen2.5-legal` alias. The alias configures context; it does not mean the model was legally fine-tuned.

| File | Responsibility |
|---|---|
| `app/config.py` | Typed configuration, relative paths and validation |
| `app/db.py` | Schema, additive migration, connection helpers and answer persistence |
| `app/parser.py` | Specialized Act PDF extraction, sections, omitted stubs, schedules and chunking |
| `app/ingest.py` | Original developer corpus-reset workflow; unsafe for an active research DB |
| `app/retrieval.py` | Query expansion, FTS/BM25, dense similarity, RRF, diversification, reranking and cross-references |
| `app/qa.py` | Model adapter, source catalog, prompt, validation, retry, refusal and logging |
| `app/security.py` | Scrypt hashes, signed sessions, CSRF, login and throttling |
| `app/main.py` | App composition, injected dependencies, question route and errors |
| `app/workspace.py` | Library, threads, pins, notes, operational views and evaluations |
| `app/imports.py` | Upload preview, numbered rule/HTML parsing and atomic indexing |
| `app/setup.py` | Fresh corpus seed, configuration and account bootstrap |
| `templates/` | User interface and print styling |
| `scripts/` | Measured model checks, evaluation, browser checks, install verification, demo and release building |
| `corpus/` | Original source PDFs and version/hash manifest |
| `eval/` | Independent 40-question dataset and expected source evidence |
| `seed/` | Sanitized corpus-only database for installation |
| `reports/` | Verification evidence and truthful daily reports |
| `docs/` | Technical, operational and interview documentation |

## System flow

```mermaid
flowchart TD
    User[Associate browser] --> Web[FastAPI and Jinja]
    Web --> Auth[Session, ownership and CSRF checks]
    Auth --> Retrieve[FTS5 plus BGE retrieval]
    DB[(SQLite corpus and research)] --> Retrieve
    Retrieve --> Rank[RRF, diversification and local reranker]
    Rank --> Expand[Bounded cross-reference expansion]
    Expand --> Catalog[Complete source passage catalog]
    Catalog --> LLM[Configured LLM selects passage IDs]
    LLM --> Validate[DB, retrieved context, prompt and source checks]
    Validate -->|valid| Render[Exact excerpts and citation links]
    Validate -->|invalid| Retry[One corrective retry, then refusal]
    Render --> Save[Thread, pins and source snapshots]
    Save --> DB
    Save --> Note[Printable research note]
```

## Corpus lifecycle

The inherited Acts contain 129 IT Act entries and 45 DPDP entries, including omitted stubs and schedules. Two official MeitY rule PDFs add 30 DPDP Rules entries and 24 IT Rules entries. The working corpus totals 228 entries and 473 chunks. Check the live database before treating these as permanent counts.

Act parsing reproduces the supplied handoff files; this does not independently authenticate their provenance or establish current commencement. `corpus/sources.json` records source URLs, hashes and versions. Original downloads remain available in the library. Normalized IT Act text removes amendment footnotes; readers must inspect the PDF when amendment history matters. Extracted rule tables may lose alignment.

An upload is a PDF or HTML of at most 20 MB, with an HTTPS official-domain source URL supplied as metadata. The server does not fetch arbitrary URLs or prove that the uploaded bytes came from that URL. Preview detects provisions; confirmation embeds them before starting the DB transaction. Existing section IDs survive updates. A replacement missing existing sections is rejected. Chunks and FTS entries are replaced atomically. Old answers and pins retain snapshots.

## Question-to-answer flow

1. Validate the signed session, CSRF token and question length (1-4,000 characters).
2. Expand a small vocabulary of everyday terms into statutory search terms. These are search synonyms, never legal answers.
3. Encode the instructed BGE query as a normalized vector. Search FTS5 and dense chunk vectors.
4. Fuse ranks with `1/(60+BM25 rank) + 1/(60+dense rank)`. Scores have different scales, so ranks are fused instead of adding raw scores.
5. Deduplicate by section, diversify candidates per document family, and retain the configured section budget. Default top chunk count is 20, per-family section count 4, initial section count 8, expanded context count at most 10.
6. Compute the existing floor from the RRF selection: dense 0.50 and fused 0.018. Optional cross-encoder reordering does not change that floor.
7. Rerank candidate question/text pairs locally. Expand referenced sections and schedules with a bounded context budget, prioritizing schedules and following newly added references.
8. Build a read-only source catalog. Each item has an ID, citation, heading and exact text. A subsection includes its lettered conditions and consequences; definitions are handled as independent terms, and schedule rows remain complete. Drop lower-priority complete passages when the prompt budget is full. Raise a visible service error if even one required complete block cannot fit.
9. Ask the real configured model for up to eight catalog IDs or `NOT_SUPPORTED`. The model does not write legal wording in production mode.
10. Resolve selected IDs to exact supplied text. Reject invented IDs, unloaded requested-Act substitution, missing/foreign citations, DB/context mismatches, text outside the actual prompt and changed quotations/penalty rows.
11. Retry invalid output once with validation feedback. If it remains invalid, refuse with `Not found in the loaded Acts` and closest sources. Weak retrieval and model `NOT_SUPPORTED` also refuse. API errors/timeouts/output truncation are service errors, not legal refusals.
12. Store the answer and generation-time source snapshots. Associate interactive answers with their user and record latency/status. Display citation links and full sources.

## Data model

`documents` stores unique document-family code, title and source file. `sections` stores unique (Act code, number), chapter, heading, text, sort order and omitted/schedule flags. `chunks` stores text and float32 embedding bytes; `chunks_fts` indexes keyword fields. `answers` stores questions, final text, citations, full retrieved snapshots, refusal information and timestamp.

`users` stores password hashes. `answer_owners` limits who can save an interactive answer. `threads` owns matter names per user. `thread_entries` links an answer once per thread and freezes cited source text. `pins` freezes section text per thread. `usage_events` records operation latency and status. `evaluation_runs` stores owner, model, state and results after each case. Foreign keys protect references; schema setup adds the model column for older evaluation tables.

## Routes

| Surface | Routes |
|---|---|
| Research | `GET /`, `POST /ask` |
| Authentication | `GET/POST /login`, `POST /logout` |
| Library | `GET /library`, `/library/{act}`, `/library/{act}/{section}`, `/sources/{act}` |
| Imports | `POST /imports/preview`, `/imports/{token}/confirm` |
| Threads | `GET/POST /threads`, `GET /threads/{id}`, `POST /threads/{id}/entries` |
| Pins | `POST /threads/{id}/pins`, `/threads/{id}/pins/{section_id}/remove` |
| Note | `GET /threads/{id}/note` |
| Evaluation | `GET/POST /evaluation`, `/evaluation/{id}`, `/evaluation/{id}/json` |
| Bundled evidence | `GET /evaluation/bundled`, `/evaluation/bundled/json` after a complete recorded run exists |
| Operations | `GET /status`, public `GET /health` |

## Security and concurrency

Passwords use salted scrypt and constant-time comparison. Sessions are signed, expire after eight hours and use strict SameSite cookies; enable secure cookies behind HTTPS. POST forms use CSRF tokens. Login failures are throttled in process. User ownership is checked server-side for matters, answers and evaluation runs. Jinja escapes source and user text. SQLite parameters carry user values.

Inference is serialized inside the web app; imports also lock indexing and inference during confirmation. Use one Uvicorn worker. Separate CLI evaluation processes do not share that in-memory lock: operators must avoid concurrent heavy model runs. This is a small private installation design, not a distributed job system.

## Evaluation interpretation

The held-out set contains 35 supported and five unsupported questions across both Acts. A supported case passes the identifier metric only if it is answered and contains every expected section. Errors fail. Refusal rate measures correct refusal on unsupported cases. Extra citations can pass this metric, so source review separately checks relevance and completeness. Exact source text and a valid citation do not guarantee the right legal operation, current law or a complete legal analysis.
