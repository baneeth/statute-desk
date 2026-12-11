# Instructions for future coding agents

Read `docs/README.md`, `PROGRESS.md`, and `README.md` before editing. This is an inherited project extended in place, not a greenfield rewrite. Preserve working code and private research.

## Required invariants

- Use only retrieved source text. Production `extractive_answers: true` makes the real model select passage IDs; server code renders exact text. Never insert canned legal answers.
- Every citation must exist in SQLite, belong to retrieved context, and quote text actually supplied in the prompt. Invalid output gets one corrective attempt, then `Not found in the loaded Acts` with closest provisions.
- Keep dense floor 0.50 and fused floor 0.018 unless the user explicitly authorizes a change. Do not alter expected evaluation sections to improve a score.
- Keep subsection conditions, exceptions, lists and consequences together. Schedules preserve complete penalty rows. Never clip a legal sentence merely to fit context.
- Keep calibration separate from the 40 held-out evaluation questions. Preserve failed experiments and distinguish errors, refusals, citation validity, relevance and completeness.
- Configuration, API keys, local account credentials, session secrets and private research must stay out of source releases. Never print them. `config.yaml`, `data/`, `.runtime/`, `.venv/` and output artifacts are ignored runtime locations.
- Do not run `app.ingest` against a database containing research. Use preview/confirm imports, stable section IDs and transactions.
- Enforce ownership and CSRF on new private routes. Store source snapshots when saving research; do not rebuild historical notes from changed live text.
- Ask no new permission for work already authorized. No portal, email or other messages to third parties without explicit authorization.

## Current state and commands

The user authorized the complete project, superseding earlier step pauses. The latest code has 56 passing automated tests. The final grouped-subsection real-model benchmark and six-case calibration are completed; inspect `reports/evaluation-results.json` and its profile/source hashes before claiming a score. The completed benchmark records 31/35 supported expected-section passes and 5/5 correct unsupported refusals; four failures remain documented. All six final calibration outcomes matched. See `PROGRESS.md` for the live checkpoint; do not assume a running process survived a session.

Use `.venv/Scripts/python.exe -m pytest -v` for the full suite. Use `python -m scripts.run_evaluation` only when no other inference run is active. Local CPU Qwen 7B takes significant time. Do not launch duplicate benchmarks. `scripts.check_local_model` runs six calibration cases, each with a five-minute budget. Run one Uvicorn worker.

After changes, update progress, relevant documentation and evidence. Report actual outcomes and dates. Day 3/4 reports are historical; later work belongs to Day 5. Do not invent human hours, manual legal sign-off, installation independence, demo completion or Drive sharing.

## Documentation map

- `docs/PROJECT_GUIDE.md`: scope, modules, data flow, schema, routes and security.
- `docs/DECISIONS.md`: design choices, observed failures and limitations.
- `docs/OPERATIONS.md`: environment, verification, release and handoff procedure.
- `docs/INTERVIEW_GUIDE.md`: project explanation and interview questions with answers.
- `reports/`: measured test/model/install/UI evidence; earlier failures are retained.

Root instructions apply throughout. `app/AGENTS.md`, `tests/AGENTS.md` and `docs/AGENTS.md` add local guidance. `agent.md` is a discovery pointer to this authoritative file.
