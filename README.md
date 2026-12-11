# Statute Desk 1.0.0

[Download release packages and the 6:30 demo](https://github.com/baneeth/statute-desk/releases/tag/v1.0.0). This repository is private; GitHub access is required.

A private, cited research workspace for Indian technology and data protection legislation. Built with Python 3.11, FastAPI/Jinja2, SQLite FTS5, local BGE embeddings, and an OpenAI-compatible model endpoint.

## Install on Windows

Prerequisites: Windows 10/11, Python **3.11 x64** from python.org (including the `py` launcher), internet access for Python packages and the first embedding-model download. A running OpenAI-compatible LLM endpoint is required for answers; library browsing, search, threads and notes work without one. Allow disk space for Python dependencies and your chosen model. CPU model inference may exceed five minutes on some machines.

Extract the release ZIP into a writable folder. Open PowerShell in that folder:

The Windows offline bundle includes dependency wheels and the local retrieval-model weights. It avoids network downloads during app installation; Python 3.11 and the separately configured LLM endpoint remain prerequisites. The smaller source ZIP downloads dependencies on first installation. Prefer a local folder outside cloud-sync directories for the installation environment.

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Username associate
```

Choose a password of 12–256 characters when prompted. The installer creates `.venv`, installs pinned dependencies, copies the **preloaded** corpus database from `seed/legal.db` on a fresh install, initializes the schema, creates your account, and caches BGE. It preserves an existing database and configuration. Network speed affects initial installation time; model downloads are not included in an under-15-minute installation claim.

```powershell
.\start.ps1
```

Open **http://127.0.0.1:8000** and sign in. Stop with Ctrl+C in the server terminal. `/health` is a public basic database-health endpoint; `/status` checks model availability after login.

## Configure the LLM

`config.yaml` is created from `config.example.yaml` and is never included in the release. Set `llm.base_url`, `llm.model`, `llm.api_key` and `llm.timeout_seconds`, then restart. Local Ollama accepts the non-secret key value `ollama`. For a remote provider, use your own credentials in this file, protect its filesystem permissions, and do not commit it. Questions and retrieved statutory text are sent to that configured service.

For the original local Qwen configuration, install Ollama from its official Windows distribution, start Ollama, then run:

```powershell
ollama pull qwen2.5:7b
ollama create qwen2.5-legal -f Modelfile
```

The custom model has an 8192-token context. Its name indicates configuration, not legal fine-tuning. The first download is several GB. The configured API URL is `http://localhost:11434/v1`. Automatic SDK retries are disabled; timeout failures show a service error rather than a legal refusal. The application permits one concurrent inference operation to avoid overwhelming a local CPU model. Run one Uvicorn worker.

For LAN hosting, use `start.ps1 -BindAddress 0.0.0.0`, put an HTTPS reverse proxy in front of it, and set `auth.secure_cookie: true`. Keep authentication enabled. Do not expose Ollama itself to the public internet.

## Use the workspace

1. **Research:** ask a question of up to 4,000 characters. Inspect the answer, citation links, retrieved text and diagnostic scores. An unsupported question returns **Not found in the loaded Acts** with the closest provisions. A model/service failure is an error and is not counted as a refusal.
2. **Library:** browse by document and chapter/part, open a full provision, inspect omitted badges, download the original file, or search literal keywords/phrases. Search is limited to 300 characters and 100 displayed matches.
3. **Threads:** create a matter with a 1–120 character name. Create it before asking a question, then save the answer into that matter. Answers are stored once per thread. Pin provisions from the library; unpin them from the thread. Each user's matters, answers and evaluation results are isolated by account.
4. **Printable note:** open a thread's printable note and use Print / save as PDF. It includes questions, answers, the exact saved cited text and pinned text snapshots. Snapshots remain unchanged when a source is updated.
5. **Evaluation:** inspect the 40 questions and expected sources, then start a real-model run. It saves results after each question and refreshes every 15 seconds. A completed bundled measured run is available immediately through the evaluation page; run a new evaluation to measure your configured endpoint. Download the run JSON. Keep the server running until completion. Restarted evaluations are marked interrupted by setup; rerun them rather than claiming partial results as a complete benchmark.
6. **Status:** view the configured model, endpoint availability and your latest 100 question operations with outcomes and elapsed time. API keys are never rendered. Server exceptions go to the Uvicorn log.

## Add or update sources

Upload a text PDF or saved HTML from India Code, e-Gazette or MeitY through the library. Supply its official HTTPS URL. The server does not fetch arbitrary URLs. Files are limited to 20 MB. Preview **every detected provision**, then confirm indexing. The original file, uploader-supplied source URL and SHA-256 digest are retained. A URL supplied by an uploader is provenance metadata, not independent proof of authenticity.

Supported document families are IT Act, DPDP Act, IT Rules and DPDP Rules. The two Acts use the existing specialized PDF parsers; numbered HTML and the two related rule PDFs use a sequential top-level parser. Scans without a text layer are not supported. Inspect previews carefully when a publisher changes layout. Replacements preserve section IDs and saved research, are indexed transactionally, and are rejected if existing provisions disappear. Do not use the older developer-only `app.ingest` reset workflow on a database containing research.

Act citations retain `[IT Act s.43A]` and `[DPDP Act s.8]`. Related-rule citations use `[IT Rules r.3]` and `[DPDP Rules r.7]`; a rule is never represented as an Act section. Schedules use `[DPDP Act Schedule]` or an appropriate numbered Schedule label.

## Corpus and legal status

The release includes both original Act PDFs and two official MeitY rule PDFs. `corpus/sources.json` records source/version metadata and hashes. The original Acts came from the handoff; their parsing is reproducible against those files. This is a versioned research corpus, not a guarantee of the law currently in force. Check original text, amendments, commencement notifications and corrigenda for the matter being researched. The DPDP Rules contain staggered commencement provisions in rule 1. The IT Rules file is labeled updated 10 February 2026; check the linked official listing for corrigenda.

The IT PDF parser removes amendment footnotes from its normalized body text. Original PDFs remain available for verification. Rule schedules retain extracted text but complex tables may lose visual alignment; consult the original source. The 66A judicial note is a separate status annotation retained from the handoff; case-law research is outside the corpus.

## Grounding and evaluation definitions

The pipeline combines FTS5/BM25 and normalized BGE cosine scores with Reciprocal Rank Fusion, expands ordinary search terms into statutory vocabulary, diversifies per document, and follows bounded Schedule/section references. A configurable local MiniLM cross-encoder reorders diversified candidates before context expansion. The original confidence gate is calculated before this reordering; its floors stay at **0.50 dense / 0.018 fused**. Strong retrieval does not establish support: the model must select supporting passages or return `NOT_SUPPORTED`.

By default, the model returns only IDs from a read-only catalog of retrieved statutory subsections and complete provisions. The server renders the selected text and its source citation. It checks citations against SQLite and retrieved context and verifies that every displayed excerpt matches the supplied source. The model cannot introduce a new amount or rewrite a clause. Invalid selections or citations trigger one corrective attempt, then refusal. Penalty rows remain complete; a context budget drops lower-priority passages instead of cutting a condition away from its consequence.

The interface labels an answer **Citation-checked** and shows the underlying provisions. Exact source fidelity does not establish that the selection fully answers the question or is currently operative. Review relevance, conditions, exceptions and commencement status. Notes preserve the full cited provision as well as the selected answer text. `extractive_answers: true` is the supported production setting; legacy generation is retained for isolated comparison tests.

`eval/questions.json` contains 35 supported questions across both Acts and 5 unsupported questions. Expected references were selected by reading stored text. `eval/expected-section-text.txt` contains that exact evidence. These questions are distinct from all calibration questions. Supported-question citation accuracy requires an answered result containing **all** expected provisions; errors count as failures. Refusal rate is correct refusals divided by the five unsupported items. Neither metric proves legal correctness. Do not report a target score as achieved without a completed saved run.

## Verify and maintain

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m scripts.check_local_model
```

Tests use temporary databases and explicitly injected model doubles; they do not establish real-model quality. The diagnostic script runs the six handoff calibration questions sequentially and prints raw selections, rendered excerpts, checks and timing. Calibration records are in `reports/calibration-review.md`, including the separately identified OFF_05 retest; earlier failed experiments are retained separately. Calibration questions are not evaluation questions.

Reset or add an account locally:

```powershell
.\.venv\Scripts\python.exe -m app.setup --username associate
```

For unattended setup, provide `STATUTE_SETUP_PASSWORD` through your deployment secret mechanism, then remove it from the environment. No default password is shipped.

Back up `data/`, `corpus/` and `config.yaml` with the server stopped. Saved answers contain research questions and should be treated as confidential client information. Session signing material is generated per installation in `data/.session-secret`. Deleting it signs everyone out.

## Troubleshoot

| Symptom | Action |
| --- | --- |
| `py` not found | Install Python 3.11 x64 with its launcher; reopen PowerShell. |
| Certificate verification error | The installer exports Windows trusted roots to `.venv/windows-ca.pem`. Ensure the enterprise root is installed in Windows, then rerun; never disable TLS verification. |
| Model unavailable | Start the configured endpoint, create/pull the configured model, and check Status. |
| CPU request times out | Try a shorter question, use a faster endpoint/model, or configure a longer interactive timeout. The six-question diagnostic has a five-minute budget. |
| First embedding load fails | Allow HTTPS access to Hugging Face and its model storage; rerun the installer. Subsequent loads use the local cache. |
| Login fails | Reset the account using `app.setup`; passwords are hashed and cannot be recovered. |
| Request expired | Reload the page to obtain a fresh CSRF token. |
| Import rejected | Check preview numbering, supported document family and official source URL. A shorter replacement is intentionally rejected. |
| Evaluation still says running after a crash | Run `app.setup --skip-user` to mark orphaned jobs interrupted, then start a new run. |
| Port occupied | Run `start.ps1 -Port 8001`. |

## Uninstall

Stop the app. Back up research first. Remove the extracted installation folder using File Explorer. This removes the environment and app data in that folder. Hugging Face and Ollama caches outside the folder are separate; remove them with those tools only if no other project needs them. This installer does not create a Windows service or registry entry.

## Release contents

Source, templates, pinned requirements, scripts, preloaded corpus/index, evaluation questions and source evidence, tests, README, CHANGELOG, progress/report records and available verification evidence. Private configuration, users, research history, session secrets, local runtime downloads and development virtual environments are excluded. See `PROGRESS.md` and `reports/` for measured results and outstanding release evidence.

The separately named `Modelfile.cpu` creates a 1.5B comparison model. That comparison failed the calibration checks in this development session and is not the validated default. It is retained to make the experiment reproducible. Do not substitute its results for the original `qwen2.5-legal` 7B model.

## Technical and interview documentation

Start with [the documentation index](docs/README.md). Future coding agents should read [AGENTS.md](AGENTS.md). [The interview guide](docs/INTERVIEW_GUIDE.md) explains the process and includes 38 technical questions with answers.

## Measured release verification

The completed local Qwen 7B evaluation achieved **31/35 supported expected-section passes (88.57%)** and **5/5 correct unsupported refusals (100%)**, taking 2,790.52 seconds. Four failures remain documented in [the evaluation summary](reports/evaluation-summary.md). [Twenty-answer source review](reports/manual-source-review.md) separately records relevance qualifications. The latest code suite has **56 passing tests**. The grouped-code offline candidate installed in **471.83 seconds** in a fresh virtual environment on this Windows machine; tests, account login, library and health passed. This is not an independently provisioned computer. See [installation evidence](reports/final-offline-install.json) for the tested candidate hash and code hashes.
