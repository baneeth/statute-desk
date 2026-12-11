# Decisions, experiments and known limits

## Preserve and extend the inherited core

The handoff already had specialized parsing, retrieval and QA tests. Inspection reproduced the original Act corpus instead of replacing it. New workspace, security and packaging features were added around the existing modules. Initial pytest collection failed because the OpenAI client dependency was missing; the initial failure log was retained rather than repeating the reported 21-test claim as a fresh verification.

## SQLite and server-rendered pages

SQLite FTS5 keeps deployment small and transactions straightforward for a private firm installation. Jinja avoids a separate frontend build and supports printable notes directly. Full scans of several hundred normalized vectors are practical at this corpus size. Larger corpora and concurrent deployments would need measured indexing, durable jobs and shared concurrency control.

## Hybrid retrieval and RRF

Keywords catch exact legal terminology; embeddings help with ordinary-language phrasing. RRF avoids pretending BM25 and cosine values share a calibrated scale. Per-document diversification improves coverage but can displace relevant Act material after adding Rules. A real calibration regression exposed that problem; local cross-encoder reranking and schedule-first cross-reference expansion improved coverage. The original floors remain unchanged.

## Why citation existence was insufficient

Experiments showed that a model could cite an existing retrieved Schedule while changing a penalty amount. Checking only citation identifiers therefore overstated confidence. Exact quote validation caught rewritten amounts, but asking a model to copy long legal passages still produced omissions. Production now asks for passage IDs and renders their source bytes server-side. This prevents invented wording while leaving relevance as a separate measured limitation.

## Why subsection grouping was added

The first passage catalog split text on lines. A model could select list items and omit the operative sentence or a final qualification. Source review detected this in the reliability and electronic-government questions. The stopped run is preserved as `reports/evaluation-line-passages-initial*.json`. Catalog units now keep numbered subsections and their clauses together, and unnumbered provisions retain their full body. Definitions and schedules use narrower independent units. A complete block exceeding the overall prompt budget produces an error instead of a clipped answer.

## Requested-law substitution

The local model selected IT Act limitation material for a question expressly about the unloaded Limitation Act, even after a corrective prompt. A generic requested-Act guard derives loaded aliases from the database and rejects substitution. It is a bounded safeguard, not a general legal entailment proof. Mixed-law questions and ambiguous names remain areas for review.

## Refusal versus failure

A low retrieval floor or `NOT_SUPPORTED` means the corpus did not support the answer. A model outage, timeout or output limit is an operational failure. The UI, logs and evaluation distinguish them. Automatic SDK retries are disabled; the application owns its one validation retry. Diagnostics bound each calibration case to five minutes.

## Research snapshots

Live source updates must not change the evidence behind an old answer. Answers retain retrieved text at generation; thread saves use those snapshots, even if the library changes before saving. Pins snapshot text when pinned. Printable notes reproduce saved material and mark the inherited 66A annotation separately.

## Installation evidence

An initial online install failed on a dependency download and a retry exceeded 15 minutes. A Windows offline bundle includes pinned wheels and retrieval-model snapshots. Fresh extraction/isolated-venv checks on this Windows machine have passed under 15 minutes. These are not tests on an independently provisioned physical computer. Python 3.11 and a separate LLM endpoint remain explicit prerequisites. Read the latest artifact hash and timing in `reports/final-offline-install.json`.

## Remaining accuracy and corpus limits

- A valid exact excerpt can address the wrong operation: the recognition/retention case is a documented example.
- An identifier-metric pass may include an unnecessary extra source. Manual review must record this.
- Original Act PDF provenance and present legal currency are not independently established by reproducible parsing.
- Scanned PDFs need OCR, which is not implemented. Changed publication layouts need preview inspection.
- Rule tables may lose visual alignment. Keep original PDFs available.
- In-process throttling/jobs/locks require one web worker and do not coordinate separate CLI processes.
- The smaller 1.5B comparison model failed calibration. It must not be promoted as a validated substitute.
- Production guarantees source fidelity and identifier checks, not legal advice, human legal sign-off or perfect entailment.
