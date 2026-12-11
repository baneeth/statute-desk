# Statute Desk interview preparation

Use this as a study guide, not a script to recite. Run the app, inspect the named functions and understand every claim. The project was inherited and extended with AI assistance; explain your actual contribution and review process honestly. Final scores must be read from completed evidence, not memorized from a partial run.

## A two-minute project explanation

Statute Desk is an installable research workspace for associates working with Indian technology and data protection legislation. Its main risk is a plausible answer with an invented or irrelevant citation. I built on an inherited Python/FastAPI core, inspected its parser and database first, and added the library, private research threads, source snapshots, printable notes, authentication, evaluation and Windows packaging.

A question goes through keyword and local embedding retrieval. Reciprocal Rank Fusion combines ranks, a local cross-encoder reranks candidates, and cross-reference expansion brings in referenced sections and schedules. The model selects IDs from actual retrieved statutory passages. The server renders the selected source text and validates citations against the database, retrieval and actual prompt. Invalid output gets one retry, then a refusal. Unsupported questions show the closest sources; model failures are visible service errors.

The important lesson was that citation existence is insufficient. A model could cite a real Schedule while changing an amount, or choose the wrong legal operation. Exact source rendering prevents invented wording. Grouping subsections preserves conditions and consequences. Relevance still needs measurement, so I kept real failures, a separate calibration set, a 40-question evaluation and source review. The app also preserves evidence snapshots so later corpus updates do not silently rewrite old research.

## End-to-end development process

1. Read the brief and handoff; inspect files, source PDFs, configuration shape and DB integrity before modifying code.
2. Reproduce original Act parsing and inspect section counts, omitted stubs, schedules and chunk vectors. Establish what is verified versus merely reported.
3. Run pytest and retain the initial dependency failure. Repair the environment, then rerun the actual suite.
4. Restore a real local model endpoint. Preserve failed connection/model experiments and distinguish them from legal refusals.
5. Run calibration queries. Investigate missed schedules, vocabulary mismatch, ranking displacement and incorrect generated amounts.
6. Add the research workspace, ownership, snapshots, login, CSRF and visible validation; exercise actual browser flows and print output.
7. Add official related-rule sources, provenance metadata and preview/confirm imports with atomic index updates.
8. Author forty independent questions from stored provisions and export the expected text for verification before measuring the model.
9. Replace unsafe model-written legal wording with validated source-ID selection. Group subsection clauses after source review found omissions.
10. Run tests and real-model evaluation; inspect twenty actual answers against original bare Act text. Preserve failed outcomes.
11. Build a corpus-only seed, isolated Windows install evidence, release documentation, checksums and a real-use demo. Keep day reports tied to actual dates.

## Architecture and retrieval questions

### 1. Why RAG rather than asking the model from memory?

The product must answer from the firm's loaded texts and expose evidence. Retrieval supplies that bounded context. The model's pretrained legal knowledge is not an authorized source. RAG alone does not guarantee truth; validation and source rendering address specific failure modes.

### 2. Why FastAPI and Jinja instead of a separate React application?

Server-rendered forms cover this workflow with one Python deployment, straightforward authentication and direct printable pages. FastAPI supports typed routes and dependency injection. A richer frontend could help large interactive workspaces later, but would add build and deployment complexity without solving grounding.

### 3. Why SQLite?

It bundles storage, transactions and FTS5 without another service. At this corpus size, scanning a few hundred vectors is practical. For many concurrent users or a much larger corpus I would measure contention and move jobs, storage or vector search accordingly rather than claim this is already distributed.

### 4. How is legal parsing different from plain PDF extraction?

Section boundaries, lettered numbers, chapters, provisos, omitted stubs, schedules and amendment notes carry meaning. The specialized Act parser preserves section structure; related rules and HTML use numbered parsing. Normalized text can lose footnote or table layout details, so originals remain downloadable and previews require inspection.

### 5. Why retain omitted provisions?

A missing number and an omitted provision are different facts. A stub preserves navigation and auditability. It must be visibly marked and must not be presented as an operative rule. Corpus numbering gaps are not automatically parser failures.

### 6. How are chunks connected to citations?

Chunks carry their section identity. Retrieval scores chunks but deduplicates to sections. Answers cite a section or schedule, and the application exposes the full source. This avoids inventing an independent citation number for an arbitrary text window.

### 7. What do embeddings contribute?

BGE maps queries and text to normalized vectors so semantically related wording can match. Dot product on normalized vectors gives cosine similarity. The chosen small English model runs locally; its snapshot is bundled in the offline distribution. It can still rank legal-sounding irrelevant material highly.

### 8. Why combine BM25 and dense retrieval?

BM25 is useful for exact terms and section vocabulary; dense retrieval helps informal paraphrases. They have different score scales. The combination improves coverage, but must be evaluated on actual questions rather than assumed superior.

### 9. Explain RRF numerically.

Each candidate gets `1/(60+keyword rank) + 1/(60+dense rank)` for ranks that exist. A chunk ranked first by both scores about 0.03279. RRF rewards agreement without directly adding incompatible BM25 and cosine scores. Section deduplication retains the best chunk evidence.

### 10. What is diversification, and what can go wrong?

The system reserves candidates per document family before merging. It reduces domination by one Act. Adding Rules exposed the trade-off: superficially relevant Rule sections displaced an Act Schedule. A local cross-encoder and schedule-first expansion improved ordering, while the original floor remained unchanged.

### 11. How does a cross-encoder differ from an embedding model?

The embedding model encodes texts independently for efficient comparison. A cross-encoder reads a question/candidate pair jointly and produces a relevance score, usually with more computation per pair. Here it reranks a small candidate pool locally; it is not a legal entailment proof.

### 12. How are cross-references handled?

The code extracts referenced section and schedule identifiers, resolves only actual stored entries and adds them within a fixed context budget. Schedules are prioritized, other references are added fairly, and newly added sources can expand further. The bound prevents uncontrolled recursive context growth.

### 13. What do the retrieval thresholds mean?

The existing dense 0.50 and fused 0.018 values are conservative weak-retrieval floors. They reject obviously unrelated material. Legal off-topic questions can pass them, so they cannot replace the model's support decision and validation. I did not change them to improve evaluation outcomes.

## Grounding and model questions

### 14. What exactly does the LLM return?

In supported production mode, a JSON array of up to eight source-catalog IDs, or `NOT_SUPPORTED`. Each ID maps to an exact retrieved passage supplied in the prompt. The server creates the displayed quotation and citation; the model cannot introduce new legal wording or amounts.

### 15. Is this a hardcoded answer system?

No. Questions are embedded and searched at runtime, and the real configured model selects among retrieved source passages. No calibration or evaluation answer is inserted into production code. Rendering stored source text is deliberate evidence handling, not a question-to-answer lookup table.

### 16. Why not let the model paraphrase?

A real experiment produced an incorrect amount with a valid retrieved citation. Identifier checks missed the wording error. Exact quote validation helped, but long copying still caused omissions. Source-ID selection removes that copying task. The trade-off is less fluent, sometimes longer answers and continued relevance risk.

### 17. What is checked before accepting an answer?

Valid selected IDs, supported citation syntax, DB existence, membership in retrieved sections, membership of quoted text in the actual model prompt, and exact normalized source wording. Penalty rows must be complete. A requested unloaded Act cannot be silently replaced by a similar provision from another loaded Act.

### 18. Why does actual prompt membership matter if a section was retrieved?

A retrieved section can be too long and only part may be sent to the model. Checking against the full retrieved text alone would allow claims from material the model never saw. The validator uses the actual catalog supplied after budgeting.

### 19. How do you avoid losing a legal qualification through truncation?

Catalog units group a numbered subsection with its list and operative consequence, or retain an unnumbered provision body. Complete lower-priority units are dropped to fit the prompt. A single oversized required unit produces a visible error. A line-based earlier version omitted conditions; that failed experiment is preserved.

### 20. Can all accepted answers still be wrong?

Source fidelity and citation validity do not prove relevance or completeness. One evaluation question about legal recognition selected retention instead. Another included an unnecessary extra Rule citation. These are recorded, not relabeled as correct legal analysis. The UI exposes full sources and the evaluation separates identifier metrics from source review.

### 21. What happens on an invalid response?

The application provides validation errors and allows one corrective model attempt. If invalidity remains, it refuses with the standard message and closest sources. Automatic SDK retries are disabled, so retry ownership is explicit. A timeout or model output limit is treated as a service error rather than a legal refusal.

### 22. Why local Ollama, and was the model fine-tuned?

A local endpoint allowed real experiments without paid API credits. Qwen 2.5 7B runs through Ollama's OpenAI-compatible API. The `qwen2.5-legal` alias sets a larger context; it is not evidence of fine-tuning. The 1.5B comparison failed calibration and was retained only as a documented experiment.

### 23. How do you manage CPU latency?

Bound prompts, small retrieval models, limited reranking, one web inference at a time, explicit timeouts and incremental evaluation persistence. Grouping source units also reduced some prompt overhead. I report measured latency and do not imply that a local 7B CPU model is fast enough for every deployment.

## Data, security and product questions

### 24. Why snapshot source text in research threads?

A later source update must not silently change evidence behind an earlier answer. The answer stores generation-time context; saving uses those snapshots even if the library changed before the save. Pins snapshot at pin time. Notes reproduce exact saved sources for auditability.

### 25. How are imports made safe for existing research?

Preview before confirmation, size/type checks, official URL metadata, embeddings computed before the transaction, stable section IDs and atomic chunk/FTS replacement. A replacement omitting existing provisions is rejected. Failure rolls back the index. Source metadata is provenance supplied by an uploader, not independent authenticity verification.

### 26. How is authentication implemented?

Salted scrypt password hashes, constant-time checks, signed expiring sessions, strict SameSite cookies, CSRF tokens and in-process login throttling. Secure cookies should be enabled behind HTTPS. No default password or real configuration is included in releases.

### 27. How do you prevent one associate reading another's matters?

Ownership is checked in the server-side queries, including threads, notes, pins, answers and evaluation history. Hiding a link is not authorization. Tests exercise attempts to access another owner's IDs. Bundled evaluation evidence is deliberately shared release data and contains fixed public test questions.

### 28. How do you prevent SQL injection and HTML injection?

User values go through parameterized SQLite queries. Jinja escapes questions, names and imported source text. Uploaded HTML is parsed as text; it is not rendered as trusted HTML. Input limits and visible errors reduce malformed requests but do not replace these controls.

### 29. What are the concurrency limits?

The web process serializes inference and coordinates indexing with in-memory locks. SQLite transactions serialize writes. This requires one Uvicorn worker; a separately launched CLI job does not share that lock. A larger system should use a durable queue and shared job coordination.

### 30. What is logged?

Question outcomes and generation snapshots are stored, with usage operation, latency and status. Status exposes model availability and a sanitized endpoint. Research questions can be confidential; logs and backups need appropriate access. Keys and passwords must never be printed into verification evidence.

## Evaluation, delivery and ownership questions

### 31. How was the evaluation set created?

Forty independent questions were mapped to inspected stored provisions, with the exact expected text exported for review. It contains 35 supported and five unsupported cases across both Acts. The separate 22 calibration questions were excluded. Expected sections are not adjusted to match model output.

### 32. What does citation accuracy measure here?

A supported case must be answered and include every expected section. An error or refusal fails that case. Extra citations may still pass the identifier metric if validated, so the source review checks whether those extras are relevant. The completed Qwen 7B run achieved 31/35 supported expected-section passes (88.57%) and 5/5 correct unsupported refusals (100%). Four failures remain documented. Report the numerator, denominator, model/profile and completed-run status with the percentage.

### 33. What does a passing pytest suite prove?

It verifies behaviors such as parsing, validation, retry/refusal, source fidelity, snapshots, authorization and import rollback using controlled fixtures. It does not establish the real model's legal quality. Separate real-model records and source review provide that evidence. The latest full code checkpoint has 56 tests passing; check the current log before quoting a later count.

### 34. How did you test installation honestly?

Fresh ZIP extraction, a fresh virtual environment, offline package/model settings, installation timing, tests and real account login/library/health checks on this Windows machine. This is stronger than running in the development venv, but is not an independent clean physical computer. The tested artifact hash and source hashes are recorded.

### 35. How do you keep secrets and private research out of the release?

The builder uses a whitelist and creates a new seed DB containing only corpus tables. It excludes configuration, users, answers, research threads, sessions, runtime downloads and development environments. A fresh file is safer than deleting private rows from a copied SQLite file, which could retain data in free pages.

### 36. What would you improve next?

Prioritize precise legal-operation selection, eliminating unnecessary citations, explicit completeness measurement, more source versions/commencement metadata, independent clean-machine testing, OCR if required, and durable job control for larger deployments. Each improvement needs measured tests; more infrastructure alone does not solve legal relevance.

### 37. What was your largest debugging lesson?

Validate the failure mode you actually care about. Existing citations did not catch changed amounts. Exact quotations did not catch wrong relevance. Individual source lines did not preserve complete conditions. Each issue required a different check or representation, and the earlier failed evidence remained available.

### 38. How did AI assistance affect your responsibility?

AI helped inspect, implement and document the code. I must still explain each module, run the actual checks, inspect sources, understand failure paths and report limitations honestly. I would distinguish inherited functionality from additions and never claim that generated code or a passing unit suite removes review responsibility.

## Demonstration rehearsal

Show install prerequisites and the actual installation evidence; sign in; browse a source and its original PDF; create a matter; ask a real question; follow citations; save the answer; pin a provision; open the printable note; ask an unsupported question; inspect completed evaluation results and latency/status. Explain one recorded failure and its fix. Do not present saved output as a live model response, or a private Drive link as publicly accessible.

Before the interview, be able to trace `answer_question`, `retrieve_sections`, `_source_passages`, `prepare_model_answer`, `index_document` and the thread-save route in the editor. Read a real raw model selection and its rendered source answer. Verify the final report's score and limitations immediately before quoting them.
