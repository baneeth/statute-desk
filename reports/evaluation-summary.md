# Final measured evaluation

Model: `qwen2.5-legal`. Completed real sequential run 3; elapsed 2790.52 seconds.

Supported expected-section accuracy: **31/35 = 88.57%**. Correct unsupported refusals: **5/5 = 100%**. Overall expected outcomes: 36/40. No service errors in this run.

The identifier metric requires every expected section. Exact source fidelity is checked separately; neither proves complete legal analysis or current law. See the twenty-answer source review for relevance qualifications.

| ID | Status | Expected outcome | Seconds |
|---|---|---|---|
| E01 | answered | Pass | 142.25 |
| E02 | answered | Pass | 46.08 |
| E03 | answered | Fail | 101.25 |
| E04 | answered | Pass | 25.39 |
| E05 | answered | Pass | 93.77 |
| E06 | answered | Pass | 104.83 |
| E07 | answered | Pass | 61.55 |
| E08 | answered | Pass | 94.7 |
| E09 | answered | Pass | 56.26 |
| E10 | answered | Pass | 97.31 |
| E11 | answered | Pass | 5.62 |
| E12 | answered | Pass | 102.36 |
| E13 | answered | Pass | 84.73 |
| E14 | answered | Pass | 48.31 |
| E15 | answered | Pass | 73.27 |
| E16 | answered | Pass | 76.64 |
| E17 | answered | Pass | 31.52 |
| E18 | answered | Pass | 69.74 |
| E19 | answered | Pass | 29.22 |
| E20 | answered | Pass | 68.88 |
| E21 | answered | Pass | 86.58 |
| E22 | answered | Pass | 95.66 |
| E23 | answered | Pass | 88.23 |
| E24 | answered | Pass | 80.53 |
| E25 | answered | Pass | 74.11 |
| E26 | refused | Fail | 81.34 |
| E27 | refused | Fail | 96.16 |
| E28 | answered | Fail | 84.16 |
| E29 | answered | Pass | 86.7 |
| E30 | answered | Pass | 84.72 |
| E31 | answered | Pass | 87.73 |
| E32 | answered | Pass | 88.94 |
| E33 | answered | Pass | 83.61 |
| E34 | answered | Pass | 91.69 |
| E35 | answered | Pass | 79.05 |
| E36 | refused | Pass | 0.05 |
| E37 | refused | Pass | 3.0 |
| E38 | refused | Pass | 0.05 |
| E39 | refused | Pass | 0.05 |
| E40 | refused | Pass | 83.27 |

## Failures and next improvements

- **E03**: selected IT Act section 7 (retention) instead of section 4 (legal recognition of writing). Both were retrieved; selection confused a shared accessibility condition with the legal trigger. Proposed prompt improvement: require selection to match the question?s operative requirement before considering common vocabulary. This remains a measured failure.
- **E26**: DPDP section 10 was retrieved, but the prompt catalog retained subsection (1), not the DPO obligations in subsection (2). Correct refusal from insufficient supplied context becomes a false refusal against the full corpus. Improve passage relevance scoring and budget allocation; prompt wording cannot recover omitted evidence.
- **E27**: expected DPDP section 11 was missing from retrieved context. The model refused. Improve candidate coverage for access/summary/recipient-identity vocabulary and Act/Rules balance, then measure on a new run. Do not invent a response from missing context.
- **E28**: section 13 was supplied, but the model selected a breach-intimation subsection of section 8. Proposed prompt improvement: distinguish a grievance prerequisite from an incident-notification duty; select the clause matching the requested sequence of remedies.

These proposals were not silently applied during the measured run. Expected sections and retrieval floors were unchanged. Source/retrieval/dataset hashes are in the JSON profile. Earlier stopped experiments remain separately named evidence.