# Day 5 report - 11 December 2026

## What I did

- Completed grounded-answer safeguards after real source review exposed altered amounts and incomplete legal lists. The model selects retrieved passage IDs; the server renders exact source text. Subsections retain conditions, exceptions and operative consequences. Invalid output gets one retry and then refusal.
- Added generic validation against substituting a loaded Act for an explicitly requested unloaded Act. Kept retrieval floors at dense 0.50 and fused 0.018.
- Completed the real local Qwen 7B evaluation: 31/35 supported expected-section passes (88.57%), 5/5 correct unsupported refusals (100%), 36/40 overall, 2,790.52 seconds. Preserved all raw selections, source prompts, timing and four failures.
- Re-ran all six handoff calibration questions against final code. All expected answer/refusal outcomes matched. The DPDP Schedule was in IN_08's actual prompt. Each case completed within five minutes.
- Read twenty actual answers against original IT Act PDF pages 8-18: 17 direct passes, two with unnecessary additional sources, one selecting the wrong legal operation. Recorded findings without claiming independent human legal sign-off.
- Verified 56 automated tests passing. The final installed candidate also passed all 56 tests, real account login, library and health checks.
- Completed an isolated offline Windows install in 471.83 seconds. The application and templates in the final package match that tested candidate. This used the same underlying Windows machine, not an independently provisioned computer.
- Completed browser checks for login, library/search, pins, mobile layout, a real unsupported-query refusal, saving research and printable-note output. Inspected the rendered one-page note; browser JavaScript errors: zero.
- Added comprehensive AI handoff Markdown files: root and scoped AGENTS.md instructions, architecture/data/schema/routes, design decisions and failures, operations, documentation index and a 38-question interview guide with answers.
- Prepared source and Windows offline release packaging with a new corpus-only seed, checksums and private-state auditing. Private accounts, answers, threads, pins, configuration and session secrets are excluded.

## Findings and limitations

- Citation validity and exact quotation do not prove the correct legal operation. Two evaluation selections were wrong and two supported questions refused because retrieval/context did not contain the required evidence. These are documented failures, not reclassified successes.
- The original Act files remain handoff sources; reproducible extraction does not independently establish provenance or legal currency. Original PDFs and version metadata remain available.
- The Google Drive connector is signed out and browser delivery is unavailable. Public sharing and submission must not be claimed until access is restored and verified. No portal message or email has been sent.

## Release recording

Completed a captioned 390-second (6:30) real-use demo and MP4 export; inspected frames across the recording. The real model request completed in 54.92 seconds. Installation evidence is clearly labeled saved playback. The source release audit passed: no private rows, configuration, runtime paths or known local secrets; required documentation and all 40 completed evaluation records present. Final archives include this report and checksums; application/templates match the isolated installed candidate. Google Drive delivery remains blocked by the signed-out connection.
