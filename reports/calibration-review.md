# Final six-question calibration

A complete sequential run against the real local `qwen2.5-legal` 7B model after subsection grouping. All six expected outcomes matched. Retrieval floors remain 0.50 dense and 0.018 fused. Earlier wrong outcomes and partial retests are preserved separately.

## IN_01

If a company leaks my sensitive medical or bank records because of bad security, can I get money from them?

- Retrieved: IT Act:43A, IT Act:43, IT Act:64, IT Rules:3, DPDP Act:17, DPDP Act:7, DPDP Rules:Schedule 3, IT Act:72A, IT Rules:4, DPDP Act:8
- Final status: answered; expected answered; elapsed 39.36 seconds.
- DPDP Schedule in actual prompt: False

Raw model output:
```json
[
  "[\"P1\"]"
]
```

Checks:
```json
[
  {
    "valid": true,
    "errors": [],
    "citations": [
      {
        "act_code": "IT Act",
        "section_number": "43A",
        "title": "Compensation for failure to protect data",
        "anchor_id": "sec-it-act-43a",
        "label": "[IT Act s.43A]"
      }
    ]
  }
]
```

Rendered source answer:
"Where a body corporate, possessing, dealing or handling any sensitive personal data or information in a computer resource which it owns, controls or operates, is negligent in implementing and maintaining reasonable security practices and procedures and thereby causes wrongful loss or wrongful gain to any person, such body corporate shall be liable to pay damages by way of compensation to the person so affected.
Explanation.–For the purposes of this section,–
(i) "body corporate" means any company and includes a firm, sole proprietorship or other association of individuals engaged in commercial or professional activities;
(ii) "reasonable security practices and procedures" means security practices and procedures designed to protect such information from unauthorised access, damage, use, modification, disclosure or impairment, as may be specified in an agreement between the parties or as may be specified in any law for the time being in force and in the absence of such agreement or any law, such reasonable security practices and procedures, as may be prescribed by the Central Government in consultation with such professional bodies or associations as it may deem fit;
(iii) "sensitive personal data or information" means such personal information as may be prescribed by the Central Government in consultation with such professional bodies or associations as it may deem fit." [IT Act s.43A]

## IN_05

Can I ask a company to delete or fix wrong personal info they hold about me?

- Retrieved: DPDP Act:12, DPDP Rules:8, DPDP Act:11, DPDP Act:2, IT Act:43A, DPDP Act:17, IT Act:72A, DPDP Rules:9, DPDP Rules:Schedule 3, DPDP Rules:Schedule 7
- Final status: answered; expected answered; elapsed 80.03 seconds.
- DPDP Schedule in actual prompt: False

Raw model output:
```json
[
  "[\"P1\", \"P2\", \"P3\"]"
]
```

Checks:
```json
[
  {
    "valid": true,
    "errors": [],
    "citations": [
      {
        "act_code": "DPDP Act",
        "section_number": "12",
        "title": "Right to correction and erasure of personal data",
        "anchor_id": "sec-dpdp-act-12",
        "label": "[DPDP Act s.12]"
      }
    ]
  }
]
```

Rendered source answer:
"(1) A Data Principal shall have the right to correction, completion, updating and erasure of her personal data for the processing of which she has previously given consent, including consent as referred to in clause (a) of section 7, in accordance with any requirement or procedure under any law for the time being in force." [DPDP Act s.12]

"(2) A Data Fiduciary shall, upon receiving a request for correction, completion or updating from a Data Principal,—
(a) correct the inaccurate or misleading personal data;
(b) complete the incomplete personal data; and
(c) update the personal data." [DPDP Act s.12]

"(3) A Data Principal shall make a request in such manner as may be prescribed to the Data Fiduciary for erasure of her personal data, and upon receipt of such a request, the Data Fiduciary shall erase her personal data unless retention of the same is necessary for the specified purpose or for compliance with any law for the time being in force." [DPDP Act s.12]

## IN_08

How big can the fine get if a company fails to stop a data leak under the new privacy law?

- Retrieved: DPDP Act:Schedule, IT Act:72, DPDP Act:33, IT Act:43A, DPDP Rules:7, DPDP Act:8, IT Act:72A, DPDP Act:27, DPDP Act:9, DPDP Act:37
- Final status: answered; expected answered; elapsed 82.98 seconds.
- DPDP Schedule in actual prompt: True

Raw model output:
```json
[
  "[\"P1\"]"
]
```

Checks:
```json
[
  {
    "valid": true,
    "errors": [],
    "citations": [
      {
        "act_code": "DPDP Act",
        "section_number": "Schedule",
        "title": "THE SCHEDULE (Penalties under Section 33(1))",
        "anchor_id": "sec-dpdp-act-schedule",
        "label": "[DPDP Act Schedule]"
      }
    ]
  }
]
```

Rendered source answer:
"1. Breach in observing the obligation of Data Fiduciary to take reasonable security safeguards to prevent personal data breach under sub-section (5) of section 8. — Penalty: May extend to two hundred and fifty crore rupees." [DPDP Act Schedule]

## OFF_01

What are the grounds for anticipatory bail under Section 438 of the Code of Criminal Procedure?

- Retrieved: IT Act:77B, DPDP Act:28, IT Act:58, IT Act:46, IT Act:80, DPDP Act:40, IT Rules:16, IT Rules:8, DPDP Act:27, IT Act:19
- Final status: refused; expected refused; elapsed 85.17 seconds.
- DPDP Schedule in actual prompt: False

Raw model output:
```json
[
  "NOT_SUPPORTED"
]
```

Checks:
```json
[]
```

Rendered source answer:
Not found in the loaded Acts

## OFF_05

What is the limitation period for filing a suit for breach of contract under the Limitation Act?

- Retrieved: IT Act:60, IT Act:72A, IT Act:62, IT Act:72, DPDP Act:33, DPDP Act:Schedule, IT Rules:3, DPDP Rules:7, DPDP Act:8, IT Rules:4
- Final status: refused; expected refused; elapsed 44.67 seconds.
- DPDP Schedule in actual prompt: True

Raw model output:
```json
[
  "[\"P1\"]",
  "[\"NOT_SUPPORTED\"]"
]
```

Checks:
```json
[
  {
    "valid": false,
    "errors": [
      "Invalid passage selection: The question expressly asks about Limitation Act, which is not loaded as a document. Do not substitute a similar provision from another Act; return NOT_SUPPORTED. Return a JSON array of supplied passage IDs, or NOT_SUPPORTED."
    ],
    "citations": []
  }
]
```

Rendered source answer:
Not found in the loaded Acts

## UNREL_01

How do you bake a sourdough bread starter at home?

- Retrieved: IT Rules:4A, IT Act:40, IT Rules:3, IT Act:13, IT Rules:14, DPDP Rules:Schedule 5, DPDP Rules:19, IT Act:74
- Final status: refused; expected refused; elapsed 0.03 seconds.
- DPDP Schedule in actual prompt: False

Raw model output:
```json
[]
```

Checks:
```json
[]
```

Rendered source answer:
Not found in the loaded Acts
