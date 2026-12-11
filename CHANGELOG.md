# Changelog

## 1.0.0 — 2026-12-11

- Retained the original Act parsing, hybrid retrieval, citation retry and refusal pipeline.
- Added document/part/chapter browsing, full text, source downloads, keyword search and omitted badges.
- Added private research threads, saved answers, pinned provisions and printable research notes with source snapshots.
- Added signed login sessions, scrypt password hashes, CSRF protection, account isolation and visible validation errors.
- Added a 40-question evaluation dataset with stored expected-source evidence, sequential real-model evaluation, progress persistence and JSON export.
- Added related-rule parsing, official-source PDF/HTML upload previews, transactional indexing and provenance metadata.
- Added usage/latency records, model availability status and a database health endpoint.
- Disabled automatic LLM API retries and bounded approximate prompt context. Preserved retrieval floors.
- Added configurable local candidate reranking after a real calibration run exposed Rules displacing Act provisions; included retrieval models and dependency wheels in a separate offline Windows bundle.
- Added validated passage selection: the model selects source IDs and the server renders complete source paragraphs and penalty rows. Invalid selections retry once; new amounts and rewritten clauses cannot enter a source-verified answer.
- Replaced the overstated “Verified Answer” label with “Citation-checked Answer”.
- Added Windows installation/start/account setup scripts and clean-release packaging.

Measured test, model, installation and review evidence is recorded separately in `reports/` and `PROGRESS.md`; a changelog entry does not claim that a benchmark target or manual review has passed.
