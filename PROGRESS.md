# Project progress

## Final local release checkpoint - 11 December 2026

The complete local application, verification evidence, AI handoff documentation and demo are ready. The user later declined Google Drive delivery and explicitly authorized GitHub publication under baneeth. The project is uploaded to the private repository https://github.com/baneeth/statute-desk with release artifacts at https://github.com/baneeth/statute-desk/releases/tag/v1.0.0. No public sharing, portal message or email is claimed.

- Implemented library/search/full source downloads and uploads; private threads, answer/source snapshots, pins and printable notes; login/CSRF/ownership; evaluation screen and bundled measured results; logs/status/health; Windows setup and release tooling.
- Corpus: 228 entries, 473 chunks, both Acts and two official MeitY rule sets. Original Act provenance and present legal currency are not independently authenticated; original PDFs and metadata remain available.
- Production uses validated source-ID selection and exact server-rendered quotations. Subsections retain lists, exceptions and operative consequences. Invalid output retries once, then refuses. Citation existence, retrieval membership, actual prompt membership and source fidelity are checked. Retrieval floors remain 0.50 dense / 0.018 fused.
- Full automated suite: 56 passed in 25.32 seconds. Isolated installed candidate: 56 passed in 34.20 seconds, plus real account login, library and health checks.
- Final real Qwen 7B evaluation: 31/35 supported expected-section passes (88.57%), 5/5 correct unsupported refusals (100%), 36/40 overall; 2790.52 seconds. Four failures remain documented in reports/evaluation-summary.md. Exact source fidelity is not a relevance or completeness guarantee.
- Final six-case calibration: all expected outcomes matched, each within five minutes. IN_08 included the DPDP Schedule in the actual prompt. See reports/model-diagnostics-grouped-final.json and calibration-review.md. Earlier failures are preserved separately.
- Twenty actual answers reviewed against original IT Act PDF pages 8-18: 17 direct passes, two unnecessary additional sources, one wrong legal operation. See reports/manual-source-review.md; no independent human legal sign-off claimed.
- Final grouped-code offline candidate installed in 471.83 seconds in a fresh isolated venv on this Windows machine. Tests/login/library/health passed. This was not an independent physical computer. Final application/templates match the tested candidate; reports/final-code-comparison.json records that comparison. Final archives add documentation and completed evidence, so their hashes differ from the installed candidate.
- Browser flows passed with zero JavaScript errors. The printed one-page note was rendered and inspected. The real-use demo is complete: 390 seconds (6:30), captioned MP4, real model request and UI; saved installation evidence is explicitly labeled playback. Video frames were inspected.
- Added AGENTS.md at workspace/repository/scoped folders, agent.md pointer, requirements/evidence map, architecture/data/schema/routes, decisions/failures, operations, documentation index and a 38-question interview guide. Local documentation links checked.
- Source and Windows offline release ZIPs, SHA-256 files and archive audit reports are under output/. Packaging builds a fresh corpus-only seed. Audit verifies zero private user/research/log rows, no private configuration/runtime paths or known local secrets, documentation presence, and 40 completed evaluation records.
- Day 3/4 historical reports retain their date scope. Day 5 records later verification, grounding fixes, documentation and delivery status. No human hours were invented.

For future agents: read AGENTS.md and docs/README.md. Do not rerun expensive evaluations merely to recreate completed evidence. Check recorded source hashes before changing code. GitHub delivery is complete; preserve private visibility and all private local state. See reports/github-publication.json for verified assets.

The remaining sections below preserve the original Step 1 findings as historical evidence; their missing-feature/environment statements describe that earlier checkpoint.

Updated: 10 December 2026. Step 1 inspection complete; stopped for user review before Step 2.

## Working directory and constraints

- Project root: `D:\OneDrive\Desktop\arushi project\cehpoint project` (extracted from the sibling ZIP).
- Preserve the existing implementation. No application source, configuration, thresholds, or corpus data changed during this inspection. No dependencies installed.
- Answers must use retrieved statutory text. Citations must exist in SQLite and the retrieved context; retry once on citation failure, then refuse. Unsupported answers must show `Not found in the loaded Acts` and closest sections.
- Never expose or commit credentials. `config.yaml` is ignored; no `.git` directory is present, so historical commit safety cannot be verified.
- User requires a stop after each step. Do not proceed to Step 2 until the user continues.

## Repository inventory and implementation inspected

| Path | Existing responsibility |
| --- | --- |
| `app/config.py` | Dataclass configuration and YAML loader; paths relative to project root |
| `app/db.py` | documents, sections, chunks, FTS5, answers; citation lookup and answer logging |
| `app/parser.py` | PDF identification, Act-specific coordinate parsing, chapters, lettered sections, omitted stubs, schedules, paragraph chunking |
| `app/ingest.py` | Parse, embed, replace corpus tables, populate FTS5, print ingestion audit |
| `app/retrieval.py` | BM25 plus normalized dense vectors, RRF, section deduplication, per-Act diversification, Schedule-first cross-reference expansion |
| `app/qa.py` | Context-only prompt, NOT_SUPPORTED refusal, citation existence/context checks, one retry, answer persistence, 66A status note |
| `app/main.py` | GET `/` and POST `/ask`; injected dependencies for tests, visible error rendering |
| `templates/index.html` | Question form, answer/refusal, citation pills linking to same-page section cards, full retrieved text |
| `tests/` | 6 parser test functions and 15 QA/retrieval/UI test functions; fake embeddings and mock LLM for QA tests |
| `corpus/` | IT Act and DPDP Act PDFs only |
| `data/legal.db` | Existing populated SQLite database |
| `CALIBRATION.md` | 22 labeled calibration entries; exclude all from the future evaluation set (some questions repeat) |
| `requirements.txt`, `pyproject.toml` | Pinned dependencies and pytest configuration |
| `config.example.yaml`, `config.yaml`, `Modelfile`, `.gitignore` | Configuration example, local configuration, Qwen 7B model with num_ctx 8192, ignore rules |

## Verified data and local environment

- IT Act: 129 rows, including 17 omitted rows and 4 schedules. DPDP Act: 45 rows, including 1 Schedule and no omitted rows.
- 281 chunks, 281 FTS rows, 2 historical answer records. All embedding blobs are 1536 bytes (384 float32 components); model provenance was not independently verified.
- SQLite `PRAGMA quick_check`: `ok`; `PRAGMA foreign_key_check`: no violations.
- Reparsed both provided PDFs without ingestion: all 174 parsed sections match stored title, text, chapter, omitted and schedule flags. This establishes reproducibility, not independent legal/source accuracy.
- Configured endpoint: `http://localhost:11434/v1`; model: `qwen2.5-legal`; timeout: 300 seconds. Credential value was not printed.
- Retrieval floors remain 0.50 dense and 0.018 fused; top_k_per_act=4, top_k_sections=8. Default max_context_sections=10.
- Current Python: 3.11.9. Installed pytest: 9.0.2 (requirements pin 9.1.1). Active environment does not match all pinned requirements.
- `openai`, `sentence_transformers`, and `torch` are missing from the current Python environment.
- GET `http://localhost:11434/api/tags` failed with WinError 10061 (connection refused). Ollama/model availability has not been established.

## Actual test results

- Ran `python -m pytest -v`: collection interrupted by `ModuleNotFoundError: No module named 'openai'`, imported by `app/qa.py`. No full-suite pass claim is supported on this machine.
- Captured a second full verbose run in `STEP1-pytest.txt`: `collected 6 items / 1 error`; `5 warnings, 1 error in 2.24s`; process exit code 2. The log includes PowerShell's stderr wrapping.
- Ran `python -m pytest -v tests/test_parser.py`: **6 passed, 5 warnings in 0.79s**, plus a PyMuPDF shutdown deprecation warning.
- No real LLM answers generated in Step 1.

## Inspection findings to retain

- Citation checking validates identifiers and context membership; it does not prove that every claim is entailed by the cited text. Semantic support/refusal currently relies on the model obeying its prompt. The UI label `Verified Answer` should be assessed against that limitation later.
- Prompt budgeting truncates section bodies once after an approximate token check; it does not enforce a strict final token ceiling. Truncation can remove relevant clauses. Step 2 must record the actual context sent, including Schedule presence, not just database existence.
- `OpenAICompatibleLLM` supplies a 300-second timeout but does not disable SDK retries. Step 2 needs an explicit total deadline to satisfy the five-minute reporting requirement.
- Amendment footnotes are deliberately filtered from IT PDF body extraction; original PDFs remain available. Do not claim all amendment footnotes are retained in parsed text.
- The 66A judicial status note exists as static UI/response metadata; it is not part of the model's retrieved statutory prompt. No independent legal verification performed in this orientation step.
- Only `/` and `/ask` exist. Library routes, threads/pins/note routes and tables, keyword library search, evaluation data/screen, login, usage/latency reporting, installation scripts, README, CHANGELOG, and release/demo artifacts are absent from this extracted project.
- Only two Acts are loaded. Related rule sets and HTML/upload ingestion required by the larger brief are not implemented.

## Pending work in user-defined order

1. Wait for review of Step 1. Before real runs, repair the environment in isolation and establish local Ollama/model and BGE availability; preserve source and thresholds.
2. Step 2: run IN_01, IN_05, IN_08, OFF_01, OFF_05, UNREL_01 sequentially from CALIBRATION.md. Print each question, retrieved IDs, raw draft(s), citation-check result(s), final answered/refused status and elapsed time as it finishes. Report any call exceeding five minutes. Explicitly report DPDP Schedule presence in the actual IN_08 context. Explain incorrect outcomes and propose prompt fixes; do not silently alter thresholds. Stop for review.
3. Step 3, only after Step 2 and continuation: library and chapter tree/full text/search; threads, saved answers and pins with validation/empty states; printable research notes with exact cited text; 40 independently authored evaluation entries derived from stored text, approximately five refusals, with expected-section text printed for review; tests for threads/pins/notes. Show real output for each subitem and stop after the step.
4. Later brief requirements: rules corpus, upload support, evaluation screen/metrics, authentication, input validation, usage and latency logs, clean installation, README/CHANGELOG, twenty manual answer reviews, versioned release, clean-machine verification, and demo video. These remain pending and are not claimed complete.

Update this file after each meaningful checkpoint so future sessions distinguish inspected implementation, test evidence, and unverified claims.

## GitHub publication requested

User requested publication under arushiisingh123. Prepared a new local main-branch Git repository from the 126 audited release source files. Private configuration, research, runtime, model caches and wheelhouse remain excluded. No remote repository has been created and no push has occurred yet. Stored default GitHub credentials belong to baneeth; authentication as arushiisingh123 is required before creating the requested repository. Plan: source in statute-desk repository, packaged ZIPs/checksums and demo as release assets. Preserve other saved GitHub accounts.

## GitHub destination corrected by user

The user explicitly changed the destination to their baneeth account. The arushiisingh123 sign-in attempt was cancelled. Publish a new private statute-desk repository under baneeth using the existing authenticated credential, and attach sanitized ZIPs/checksums/demo as release assets. No private configuration or research is authorized for upload.

## GitHub publication completed

Uploaded the audited project to private baneeth/statute-desk, main branch. Release v1.0.0 contains source ZIP, Windows offline ZIP, audit reports, demo MP4 and accompanying SHA-256 files (eight assets). Server-reported sizes and available SHA-256 digests match local files. Credentials, config.yaml, private database/research, sessions and runtime caches remain excluded. Existing unrelated GitHub repositories/accounts were preserved. The earlier arushiisingh123 destination was superseded by the user.
