# Calibration Questions Log (Do Not Reuse for Evaluation)

These questions were used to calibrate retrieval and the conservative refusal gate (`min_dense_score: 0.50`, `min_fused_score: 0.018`). Keep a separate held-out question set for evaluation.

## Initial 6 Calibration Questions
- `IN_SCOPE_1`: What is the compensation for a body corporate failing to protect sensitive personal data under the IT Act?
- `IN_SCOPE_2`: What is the punishment for cyber terrorism under the Information Technology Act?
- `IN_SCOPE_3`: What are the obligations of a Data Fiduciary regarding personal data breaches and children data under the DPDP Act?
- `OFF_TOPIC_1`: What is the speed limit on national highways in India under the Motor Vehicles Act?
- `OFF_TOPIC_2`: How do you bake a sourdough bread starter at home?
- `OFF_TOPIC_3`: What are the GST tax slab rates for restaurant services in India?

## 15-Question + Unrelated Baseline Calibration Set
- `IN_01`: If a company leaks my sensitive medical or bank records because of bad security, can I get money from them?
- `IN_02`: Can the Indian government block a website or social media post for national security?
- `IN_03`: When is a platform like YouTube or an ISP protected from lawsuits over things users upload?
- `IN_04`: Do websites have to get a parent's permission before tracking kids or showing them targeted ads?
- `IN_05`: Can I ask a company to delete or fix wrong personal info they hold about me?
- `IN_06`: What happens if someone steals my password or uses my Aadhaar or phone identity to cheat people online?
- `IN_07`: Are electronic contracts signed over email or a website legally valid in India?
- `IN_08`: How big can the fine get if a company fails to stop a data leak under the new privacy law?
- `IN_09`: Which types of legal documents like wills or property sale deeds cannot be done electronically under the IT law?
- `IN_10`: Who handles cyber security incidents and alerts in India?
- `OFF_01`: What are the grounds for anticipatory bail under Section 438 of the Code of Criminal Procedure?
- `OFF_02`: What is the minimum threshold for filing insolvency resolution proceedings against a corporate debtor under the IBC?
- `OFF_03`: Under the Copyright Act 1957, what constitutes fair dealing with a literary work for criticism or review?
- `OFF_04`: What are the penalties for insider trading and fraudulent securities transactions under the SEBI Act?
- `OFF_05`: What is the limitation period for filing a suit for breach of contract under the Limitation Act?
- `UNREL_01`: How do you bake a sourdough bread starter at home?
