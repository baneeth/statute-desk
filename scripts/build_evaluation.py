"""Author-held-out questions mapped to provisions inspected in the bundled SQLite corpus."""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PAIRS = [
    ("What cryptographic system and hash function does the IT Act use to authenticate an electronic record?", ["IT Act:3"]),
    ("Which features make an electronic authentication technique reliable under the IT Act?", ["IT Act:3A"]),
    ("What accessibility condition must an electronic record satisfy to meet a legal requirement for written information?", ["IT Act:4"]),
    ("How can an electronic signature satisfy a legal requirement that a document bear a person's signature?", ["IT Act:5"]),
    ("Can government filings, licence grants and fee payments use prescribed electronic forms?", ["IT Act:6"]),
    ("What information about origin, destination and dispatch must be kept when retaining an electronic record?", ["IT Act:7"]),
    ("Does the IT Act give someone a right to insist that a government department accept an electronic document?", ["IT Act:9"]),
    ("When is an automatically sent electronic record attributed to its originator?", ["IT Act:11"]),
    ("What happens when the originator makes an electronic record binding only after acknowledgment, but none arrives?", ["IT Act:12"]),
    ("When does dispatch of an electronic record occur, and where is it deemed dispatched?", ["IT Act:13"]),
    ("For what period is a record deemed secure after a security procedure is applied?", ["IT Act:14"]),
    ("Whose control over signature creation data is required for a secure electronic signature?", ["IT Act:15"]),
    ("Who appoints the Controller of Certifying Authorities and who controls the Controller's functions?", ["IT Act:17"]),
    ("Can the Controller supervise Certifying Authorities and maintain a publicly accessible disclosure database?", ["IT Act:18"]),
    ("Is a licence to issue electronic signature certificates transferable or heritable?", ["IT Act:21"]),
    ("May a Certifying Authority issue new certificates while its licence is suspended?", ["IT Act:25"]),
    ("What security and reliability procedures must a Certifying Authority follow?", ["IT Act:30"]),
    ("What must a Certifying Authority disclose about its practices and the revocation or suspension of its certificate?", ["IT Act:34"]),
    ("How long may a Digital Signature Certificate remain suspended without a hearing?", ["IT Act:37"]),
    ("What must a subscriber do when the private key corresponding to a certificate is compromised?", ["IT Act:42"]),
    ("Does the DPDP Act apply to personal data processed by an individual for a personal or domestic purpose?", ["DPDP Act:3"]),
    ("What are the two permitted bases for processing personal data for a lawful purpose under the DPDP Act?", ["DPDP Act:4"]),
    ("In which languages must a Data Principal be able to access the notice accompanying a consent request?", ["DPDP Act:5"]),
    ("Does withdrawing consent invalidate processing that was lawful before withdrawal?", ["DPDP Act:6"]),
    ("Can personal data be processed to respond to a life-threatening medical emergency?", ["DPDP Act:7"]),
    ("Where must the Data Protection Officer of a Significant Data Fiduciary be based and to whom must the officer be responsible?", ["DPDP Act:10"]),
    ("Can a Data Principal request a summary of processing and the identities of other fiduciaries receiving the data?", ["DPDP Act:11"]),
    ("Must a Data Principal use the fiduciary's grievance mechanism before approaching the Board?", ["DPDP Act:13"]),
    ("Can a Data Principal nominate another individual to exercise rights after death or incapacity?", ["DPDP Act:14"]),
    ("What duties does a Data Principal have concerning impersonation and false or frivolous complaints?", ["DPDP Act:15"]),
    ("Who may restrict the countries or territories to which a fiduciary transfers personal data?", ["DPDP Act:16"]),
    ("Is the Data Protection Board a body corporate capable of holding property and suing in its own name?", ["DPDP Act:18"]),
    ("What expertise must members of the Data Protection Board possess?", ["DPDP Act:19"]),
    ("What is the term of office of Board members, and are they eligible for reappointment?", ["DPDP Act:20"]),
    ("What disqualifies a Board member, and must the member be heard before removal?", ["DPDP Act:21"]),
    ("What is the statutory minimum wage for a restaurant worker in Delhi?", []),
    ("How many days of paid maternity leave does the Maternity Benefit Act provide?", []),
    ("What stamp duty rate applies to a residential conveyance in Maharashtra?", []),
    ("Which ingredients and oven temperature are needed for a chocolate sponge cake?", []),
    ("What is the appeal deadline for a trademark registration refusal under the Trade Marks Act?", []),
]


def main():
    conn = sqlite3.connect((ROOT / "data/legal.db").as_uri() + "?mode=ro", uri=True)
    items, evidence = [], []
    for index, (question, expected) in enumerate(PAIRS, 1):
        key = f"E{index:02d}"
        items.append(dict(id=key, question=question, expected_sections=expected, should_refuse=not expected))
        evidence.append(f"{key}: {question}\nExpected: {', '.join(expected) if expected else 'REFUSE'}")
        for ref in expected:
            act, number = ref.split(":")
            row = conn.execute("SELECT text FROM sections WHERE act_code=? AND section_number=?", (act, number)).fetchone()
            if not row:
                raise ValueError(f"Expected provision missing: {ref}")
            evidence.append(row[0])
        evidence.append("\n" + "=" * 72 + "\n")
    conn.close()
    folder = ROOT / "eval"
    folder.mkdir(exist_ok=True)
    (folder / "questions.json").write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (folder / "expected-section-text.txt").write_text("\n\n".join(evidence), encoding="utf-8")
    print("\n\n".join(evidence))


if __name__ == "__main__":
    main()
