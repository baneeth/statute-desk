# Operations, verification and AI handoff

## Start or resume

Read root `AGENTS.md`, `PROGRESS.md` and the current evaluation JSON. Verify running processes before starting another model job. The working `.venv` is a development environment; isolated installation evidence comes from a fresh ZIP extraction and virtual environment. Private local bootstrap credentials are in ignored local files; never copy them into reports or release packages.

For an installation, follow the root README: Python 3.11 x64, extract the ZIP, run `install.ps1 -Username associate`, choose a strong password, configure the OpenAI-compatible endpoint, then run `start.ps1`. The offline bundle supplies wheels and retrieval weights. Ollama and its Qwen model are separate prerequisites. The app is at `http://127.0.0.1:8000` by default. One worker only.

## Verification commands

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m scripts.check_local_model --output model-diagnostics-grouped-final.json
.\.venv\Scripts\python.exe -m scripts.run_evaluation
.\.venv\Scripts\python.exe -m scripts.build_release --offline
.\.venv\Scripts\python.exe -m scripts.verify_windows_install output/statute-desk-1.0.0-windows-offline.zip
```

Run real model jobs sequentially. `check_local_model` prints each of six cases as it finishes and stores raw selection, rendered answer, retrieved IDs, validation, status, time and Schedule presence. `run_evaluation` stores every case and source/prompt evidence incrementally. Source hashes identify the measured implementation. Do not change QA/retrieval code or the dataset during a run.

Ordinary pytest uses fixture models, not real inference. Its pass count does not establish model quality. `scripts/browser_smoke.py` is an optional Playwright development check against a running real app. Browser/demo tooling is not required by the installed product. Generated PDFs must be rendered and inspected before delivery.

## Evidence interpretation

Use the latest completed report, not whichever filename contains the word final. Earlier connection failures, 1.5B failures, wrong-amount experiments and interrupted runs are retained deliberately. `status: running` is not a completed benchmark. An interrupted process may leave an on-disk partial report; confirm DB job state and add an explicit interruption note. Setup marks orphaned DB evaluations interrupted; do not run setup on an active benchmark database.

The source review should inspect twenty actual answers alongside the original bare Act text, record PDF page references, explain wrong or incomplete selections, and distinguish machine review from independent human legal sign-off. Do not manufacture a perfect review to match a numerical metric.

## Release checklist

1. Finish the real 40-case run and six calibration cases; retain all raw evidence.
2. Complete source review, UI and printable-note verification. Fix material citation paths and record remaining measured failures.
3. Update `PROGRESS.md`, README, CHANGELOG and actual-date Day 5 report. Preserve Day 3/4 history.
4. Build source and offline ZIPs. The builder creates a new corpus-only seed from documents, sections, chunks and FTS; it does not delete private rows from a copied database.
5. Verify no `config.yaml`, users, answers, threads, pins, session secrets or runtime directories enter the package. Include docs, agent guidance, tests, source provenance, expected source text and measured evidence.
6. Verify the candidate in a fresh isolated environment; record tested code hashes and artifact hash. If packaging is rebuilt only to add reports, disclose that the install evidence refers to the tested candidate hash and compare code hashes.
7. Record a real 5-8 minute demo. Saved installation evidence must be labeled as playback. Real UI/model steps must use actual responses. Validate duration and inspect the video.
8. Create SHA-256 files. Upload sanitized release/demo through the authorized Drive connection and verify metadata. A private upload link is not proof that a reviewer can access it; verify sharing. No portal message or email is authorized by file delivery alone.

## Backups and recovery

Stop the server and back up `data/`, `corpus/` and private configuration. Restore them together. Re-running account setup can reset a password; deleting the session secret signs everyone out. Use transactional imports for source updates. Do not run the original corpus-reset command on saved research.

If inference is slow, inspect model availability and the measured prompt budget. Do not lower refusal thresholds to make a test pass. If the model is absent, create the alias from the supplied Modelfile or configure a working endpoint. Errors should remain visible as errors. For a crashed evaluation, preserve its partial evidence and start a clearly identified new run.
