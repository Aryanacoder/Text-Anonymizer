"""An example profile pack for an invented company, Acme Health, that shares patient letters
and support tickets with an AI assistant. Use it with:

    PYTHONPATH=examples/acme TEXTANON_PROFILE=acme_profile textanon serve

Every key is optional; see textanon/profiles.py for what each one does.
"""

PROFILE = {
    "context": "The documents belong to Acme Health, a chain of clinics; they are patient letters, referrals "
               "and support tickets that are given to an AI assistant after masking.",
    "owner": "Acme Health: Acme Health Inc., ACME HEALTH, アクメヘルス",
    "types": {
        "patient_id": "patient or insurance numbers (\"PT-004512\", \"保険者番号 12345678\")",
        "clinic": "names of clinics, hospitals and pharmacies other than Acme Health's own",
    },
    "patterns": [
        ("patient_id", r"\b(PT-\d{6})\b"),
        ("patient_id", r"(保険者番号\s*[:：]?\s*\d{6,8})"),
    ],
    "keep": ["WHO", "ICD-10"],
    "keep_desc": ["diagnosis codes (ICD-10)", "drug names", "lab values"],
    "roles": ["attending physician", "主治医", "nurse", "看護師"],
    "prefixes": ["Nurse"],
    "file_hint": "file names often carry the patient and the clinic (\"referral_Laura Chen_Northside\"); "
                 "report those too.",
}
