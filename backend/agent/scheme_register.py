"""Literal transcription of CO-POL-014 Annexure B, printed pp5–6.

This is a versioned policy register, not generated sales data or inferred schemes.
Codes outside these 18 entries require a new circular; never extrapolate quarters.
"""
from calendar import monthrange

POLICY_SOURCE = {
    "document": "CO-POL-014 v4.2, Annexure B, pp5–6; §§4.1–4.6, pp2–3",
    "source_file": "data-pack/02_trade_terms_and_returns_policy.pdf",
    "source_sha256": "b73017620878d339dd326a4d0215a6837ef7c07d28672bf48ba18726dcd35271",
    "basis": "Manually transcribed registered circulars; no implied approval of a proposed order.",
}
TIER_A = ("PFL1001", "PFL1002", "PFL1003", "PFL1101", "PFL1102", "PFL1103", "PFL1105", "PFL1202", "PFL1301", "PFL1303")
TIER_B = ("PFL1004", "PFL1104", "PFL1201", "PFL1302", "PFL1401")


def registered_schemes() -> list[dict]:
    entries = []
    for year, month, fiscal, quarter in (
        (2024,6,25,1),(2024,9,25,2),(2024,12,25,3),(2025,3,25,4),
        (2025,6,26,1),(2025,9,26,2),(2025,12,26,3),(2026,3,26,4),
        (2026,6,27,1),(2026,9,27,2),
    ):
        early = (year, month) < (2024,12)
        for tier in ("A",) if early else ("A","B"):
            entries.append({"scheme_code":f"QS-FY{fiscal}Q{quarter}-{tier}",
                "circular":f"SC/{year%100:02}/{month:02}", "tier":tier,
                "valid_from":f"{year}-{month:02}-22",
                "valid_to":f"{year}-{month:02}-{monthrange(year,month)[1]}",
                "eligible_skus":list(TIER_A if tier=="A" else TIER_B),
                "paid_ratio":10,"free_ratio":1 if early or tier=="B" else 2,
                "minimum_multiplier":"1.5", "policy_page":5 if (year,month,tier)<(2026,3,"B") else 6})
    return entries
