# Application code guidance

Inherit the root `AGENTS.md`. `qa.py` owns answer policy; `retrieval.py` owns ranking; neither should contain evaluation answers or section-specific answer shortcuts. Keep model selection IDs separate from rendered source wording. Preserve one retry, prompt-membership checks and requested-unloaded-Act validation.

`main.py` composes injected dependencies. `workspace.py` handles library, private research, status and evaluation. `imports.py` parses previews and indexes confirmed sources transactionally. `security.py` owns sessions, password hashing and CSRF. Schema changes in `db.py` need additive migration for existing installations.

Do not change QA/retrieval during a measured benchmark. Compare its recorded source hashes. API/model exceptions are service errors, never successful legal refusals. Preserve exact generation-time source snapshots. Escape source/question text through Jinja; do not mark imported HTML safe.
