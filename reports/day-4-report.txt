DAY 4 REPORT — 10 DECEMBER 2026
Draft based on work actually implemented and verified on 10 December. Final benchmark, release and demo results must be recorded on their actual completion date.

What I did
- Inspected the inherited application and database before extending it. Verified the original 129 IT Act and 45 DPDP Act entries, indexed chunks and database integrity, and reproduced the stored Act text with the existing parser.
- Repaired the local Python environment and installed the real BGE embedding model. The initial full test run had been blocked by a missing OpenAI client dependency.
- Implemented the document library with chapter/part browsing, keyword search, full text, omitted badges, original source downloads and citation links to individual provisions.
- Implemented private research threads, saved answers, pin/unpin actions and printable research notes. Saved answers and pinned sources retain text snapshots when the library changes.
- Added login with hashed passwords, signed sessions, CSRF checks, account isolation, input validation and visible error/empty states.
- Authored 40 independent evaluation questions using stored statutory text, including five unsupported questions, and generated an evidence file containing every expected provision's exact stored text. Kept calibration questions separate.
- Built the evaluation screen with sequential real-model runs, per-question persistence, explicit error outcomes, citation accuracy/refusal metrics and downloadable results.
- Downloaded and indexed two official MeitY rule sources, recording versions, source URLs and hashes. Added source-upload previews and transactional PDF/HTML indexing while preserving existing research.
- Added model availability status, question usage/latency records, a health endpoint, Windows setup/start scripts, installation documentation and a changelog.
- Verified 41 automated tests passing at the latest Day 4 checkpoint. Browser checks covered login, library/search, pinning, mobile layout, a real retrieval refusal, saving that refusal and printable-note output.
- Built a sanitized corpus-only release seed and ZIP packaging workflow that excludes accounts, private research, configuration, session secrets and local runtime downloads.

Learned / blocked on
- Citation existence and retrieved-context membership do not prove that every generated claim is supported. The interface now accurately describes this as citation checking and shows the source text for review.
- The supplied Ollama endpoint and model were not present on this machine. Five initial model-call attempts failed with connection errors; the unrelated calibration question refused at the retrieval floor. The DPDP Schedule was present in the actual IN_08 prompt.
- Installed a local Ollama runtime and downloaded the original Qwen 7B model. Its first supported calibration question answered with a valid section 43A citation in 190.75 seconds. The remaining diagnostics and the 80 percent evaluation target were not yet established at this checkpoint.
- Detected a retrieval regression after adding the Rules. Added a configurable local relevance reranker, restored the DPDP Act Schedule for IN_08, preserved the retrieval thresholds, and strengthened checks against bare-citation answers. The smaller comparison model did not meet the calibration requirements.
- An isolated installation attempt stopped on a dependency-download timeout. Increased the network timeout and began a retry; no successful under-15-minute clean-machine installation is claimed here.

Next work
- Finish the real-model diagnostics and complete a measured evaluation run.
- Review twenty actual generated answers against their sources and document findings.
- Complete installation verification, the final versioned release and the real-use demonstration recording, recording these results on their actual completion date.

