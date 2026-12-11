# Requirements and evidence map

The user authorized completing the whole inherited project. Earlier step-by-step pauses were superseded. Day 3, Day 4 and Day 5 reports must describe work on its actual date. Preserve existing implementation rather than replacing it wholesale.

| Requirement | Implementation/evidence | Qualification |
|---|---|---|
| IT Act and DPDP Act corpus plus two related rule sets | corpus manifest, original PDFs, SQLite entries | 228 entries; original Act provenance not independently authenticated |
| PDF/HTML upload, section parser and tree | imports.py, parser.py, library routes | Supported document families; text PDFs only; preview inspection required |
| Keyword plus local dense retrieval | retrieval.py, FTS5, BGE, RRF | Floors fixed at 0.50 and 0.018 |
| Cross-referenced schedules/sections | bounded expansion and real IN_08 prompt evidence | Context is budgeted; expansion is not unlimited |
| Source-only cited answers | qa.py source-ID selection and exact rendering | Fidelity does not prove correct relevance or currency |
| Citation existence and retrieved/prompt membership | validators and regression tests | Invalid output retries once, then refuses |
| Honest not-found with closest sources | weak retrieval gate, NOT_SUPPORTED and invalid-output refusal | Model/API errors remain service errors |
| Library full text, omitted badges, original downloads and search | workspace.py and templates | Original PDFs retain formatting/footnotes |
| Matters, saved answers and pins | owner-scoped tables/routes and source snapshots | Historical saved sources survive live updates |
| Printable research note | note template and print CSS; rendered PDF inspection | Includes saved answers, cited text and pins |
| Login, settings, usage and latency | security.py, config loader, status/health and event tables | One-worker private deployment; HTTPS configuration for LAN hosting |
| Forty independent evaluation questions with expected sources | eval/questions.json and expected-section-text.txt | 35 supported, five unsupported; calibration excluded |
| Evaluation screen and at least 80% citation accuracy | completed real run: 31/35 = 88.57%; all five refusals correct | Four failures retained; metric is expected-section coverage |
| Twenty answers reviewed against bare Act text | manual-source-review.md, original PDF pages 8-18 | Agent-assisted review: 17 direct, two qualified, one wrong operation |
| Parser/citation/refusal/threads/pins/note tests | final-tests.txt and isolated installed-candidate tests | 56 passing; fixture tests do not establish model quality |
| Installable preloaded package | install/start scripts, corpus-only seed and offline wheels/models | Python 3.11 and separate LLM endpoint are prerequisites |
| Under-15-minute installation evidence | grouped-code candidate: 471.83 seconds, login/library/health passed | Fresh isolated venv on the same Windows machine; not independent PC |
| README, CHANGELOG and versioned ZIP/checksum | root docs, build_release.py and release audit | Excludes private runtime data |
| Five-to-eight-minute real-use demo | record_demo.py and demo-recording.json | Captions; saved installation evidence labeled as playback |
| Drive release/video sharing | delivery connection required | Connector signed out and browser unavailable; no upload/public access claimed |
| AI handoff and interview preparation | AGENTS.md files, docs index and interview guide | 38 questions with answers and actual measured limitations |

Out of scope: case-law search, public legal advice and unrelated laws. The inherited 66A note is a separate status annotation rather than a case-law corpus. No portal messages or emails are authorized by artifact preparation alone.

For live release state read PROGRESS.md. The completed JSON reports, their source hashes and artifact checksums are authoritative over narrative summaries. No score, timing or sharing claim should be inferred from the existence of a filename containing final.
