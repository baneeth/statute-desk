# Test guidance

Inherit root instructions. Unit tests use temporary databases and deterministic injected model/embedding doubles. Clearly identify fixture data; it is not real-model evidence. Avoid network calls in the ordinary pytest suite.

Cover behavior: citation existence/context/prompt membership, amount changes, full legal conditions, retry/refusal, source snapshot survival, ownership, CSRF, validation, import rollback and bundled-result completeness. Update fixtures when statutory grouping changes; do not weaken safety assertions to make tests pass.

Real-model calibration and held-out evaluation are separate scripts and reports. Keep their failures. An identifier pass does not prove relevance, completeness or current legal status.
