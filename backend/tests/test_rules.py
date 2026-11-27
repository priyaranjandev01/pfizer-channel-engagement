"""Synthetic boundary cases only; no test records are written to company data."""
from datetime import date, timedelta

import pytest

from agent.rules import claim_window, invoice_identity, observed_quantity, prior_claims, pts_valuation, review_claim
from agent.schemas import SourceRecord


def record(table="expiry_claims", row=2, included=True, **values):
    return SourceRecord(source_file=f"{table}.csv", source_row=row,
        provisional_analysis_included=included, values={
            "claim_no": "CLM1", "stockist_code": "STK1", "cnf_code": "CF1",
            "sku_code": "SKU1", "batch_no": "B1", "claim_date": "2026-06-15",
            "claim_type": "Near expiry", "expiry_date_as_claimed": "2026-06-30",
            "qty_claimed": "12", "claim_value_inr": "1.2", "original_invoice_ref": "INV1",
            **values,
        })


@pytest.mark.parametrize("kind,offset,outcome", [
    ("Near expiry", -91, "conflict"), ("Near expiry", -90, "pass"),
    ("Near expiry", -1, "pass"), ("Near expiry", 0, "needs_review"), ("Near expiry", 1, "conflict"),
    ("Expired", -1, "conflict"), ("Expired", 0, "needs_review"),
    ("Expired", 1, "pass"), ("Expired", 90, "pass"), ("Expired", 91, "conflict"),
    ("Breakage in transit", -1, "conflict"), ("Breakage in transit", 0, "pass"),
    ("Breakage in transit", 7, "pass"), ("Breakage in transit", 8, "conflict"),
    ("Short supply", -1, "conflict"), ("Short supply", 0, "pass"),
    ("Short supply", 7, "pass"), ("Short supply", 8, "conflict"),
])
def test_inclusive_window_boundaries_and_expiry_overlap(kind, offset, outcome):
    anchor = date(2026, 6, 30)
    result = claim_window(kind, (anchor + timedelta(days=offset)).isoformat(), anchor.isoformat(), anchor.isoformat())
    assert result.outcome == outcome
    assert result.calculations["days_from_anchor"] == str(offset)
    assert any("receipt" in a for a in result.assumptions)


@pytest.mark.parametrize("kind,claimed,expiry,invoice", [
    ("LBE", "2026-06-01", "2026-06-30", ""),  # no unconfirmed coding alias
    ("Expired", "2026-06-01", "invalid", ""),
    ("Near expiry", "", "2026-06-30", ""),
    ("Expired", "2024-03-01", "2024-02-01", ""),  # unavailable earlier version
    ("Short supply", "2026-06-01", "2026-06-30", ""),
])
def test_unknown_dates_types_or_policy_do_not_become_passes(kind, claimed, expiry, invoice):
    assert claim_window(kind, claimed, expiry, invoice).outcome == "needs_review"


def test_missing_invoice_uses_dated_exception_and_not_remarks_as_approval():
    current = invoice_identity(record(original_invoice_ref="", remarks="AM approved"), [])
    assert current.outcome == "needs_review" and "written Area Manager" in current.message
    historic = invoice_identity(record(original_invoice_ref="", claim_date="2024-06-01"), [])
    assert historic.outcome == "needs_review" and "began 1 April 2025" in historic.message


@pytest.mark.parametrize("mismatch", [
    {"stockist_code": "STK2"}, {"cnf_code": "CF2"}, {"sku_code": "SKU2"},
    {"batch_no": "B2"}, {"invoice_no": "INV2"},
])
def test_invoice_identity_requires_all_recorded_identifiers(mismatch):
    invoice = record("primary_sales", invoice_no="INV1")
    invoice.values.update(mismatch)
    assert invoice_identity(record(), [invoice]).outcome == "conflict"


def test_matching_invoice_and_missing_extract_have_different_results():
    assert invoice_identity(record(), [record("primary_sales", invoice_no="INV1")]).outcome == "pass"
    assert invoice_identity(record(), []).outcome == "needs_review"


@pytest.mark.parametrize("qty,outcome,excess", [("12", "pass", "0"), ("13", "conflict", "1")])
def test_quantity_includes_free_excludes_future_wrong_identity_and_exact_repeats(qty, outcome, excess):
    sale = record("primary_sales", invoice_date="2026-06-01", invoiced_qty="10", free_qty="2")
    future = sale.model_copy(deep=True)
    future.values["invoice_date"] = "2026-06-16"
    wrong = sale.model_copy(deep=True)
    wrong.values["stockist_code"] = "STK2"
    duplicate = sale.model_copy(deep=True)
    duplicate.provisional_analysis_included = False
    duplicate.exact_duplicate_of_source_row = 2
    result = observed_quantity(record(qty_claimed=qty), [sale, future, wrong, duplicate])
    assert result.outcome == outcome
    assert result.calculations["observed_paid_plus_free_packs"] == "12"
    assert result.calculations["excess_over_observed_packs"] == excess
    assert len(result.sources) == 2


@pytest.mark.parametrize("qty", ["0", "-1", "0.5", "NaN", "Infinity", ""])
def test_invalid_pack_quantity_is_not_valued_or_compared(qty):
    assert observed_quantity(record(qty_claimed=qty), []).outcome == "needs_review"
    assert pts_valuation(record(qty_claimed=qty), [record("sku_master", pts_inr="0.1")]).outcome == "needs_review"


def test_missing_supply_and_normalized_equal_candidates_need_review():
    assert observed_quantity(record(), []).outcome == "needs_review"
    row = record("primary_sales", invoice_date="2026-06-01", invoiced_qty="10", free_qty="2")
    row.normalized_duplicate_of_source_row = 100
    assert observed_quantity(record(), [row]).outcome == "needs_review"


@pytest.mark.parametrize("field,value", [("free_qty", ""), ("invoiced_qty", "-1"), ("invoice_date", "unknown")])
def test_invalid_supply_rows_do_not_establish_a_ceiling(field, value):
    row = record("primary_sales", invoice_date="2026-06-01", invoiced_qty="10", free_qty="2")
    row.values[field] = value
    assert observed_quantity(record(), [row]).outcome == "needs_review"


def test_prior_search_keeps_partial_claims_for_review_and_ignores_future():
    earlier = record(row=3, claim_no="CLM0", claim_date="2026-06-01", qty_claimed="2", status="Credited", credit_note_date="2026-07-01")
    later = record(row=4, claim_no="CLM2", claim_date="2026-07-01")
    first = prior_claims(record(), [earlier, later])
    assert first.outcome == "needs_review" and first.calculations["earlier_or_same_day_records"] == "1"
    assert "do not prove duplicate" in first.message
    assert prior_claims(record(), [later]).outcome == "pass"
    assert prior_claims(record(), [record(row=5, claim_no="CLM3", claim_date="2026-06-15")]).outcome == "needs_review"


def test_valuation_uses_decimal_and_keeps_reconstructed_amount_separate():
    sku = record("sku_master", pts_inr="0.1")
    result = pts_valuation(record(), [sku])
    assert result.outcome == "pass"
    assert result.calculations["reconstructed_claim_value_inr"] == "1.2"
    assert pts_valuation(record(claim_value_inr="1.3"), [sku]).outcome == "conflict"
    missing = pts_valuation(record(claim_value_inr=""), [sku])
    assert missing.outcome == "needs_review"
    assert missing.calculations["reconstructed_claim_value_inr"] == "1.2"
    assert "recorded_claim_value_inr" not in missing.calculations


def test_batch_gap_does_not_prevent_independent_invoice_window_check():
    claim = record(claim_type="Short supply", claim_date="2026-06-09")
    rows = {"claim_records": [claim], "invoice_records": [record("primary_sales", invoice_no="INV1", invoice_date="2026-06-01")]}
    checks = {r.rule_id: r for r in review_claim(rows)}
    assert checks["batch_identity"].outcome == "needs_review"
    assert checks["claim_window"].outcome == "conflict"
    assert checks["required_evidence"].outcome == "needs_review"


def test_mismatched_batch_cannot_supply_trusted_expiry_for_window():
    checks = {r.rule_id: r for r in review_claim({"claim_records": [record()],
        "batch_records": [record("batch_master", sku_code="SKU2", expiry_date="2026-06-30")]})}
    assert checks["batch_identity"].outcome == "conflict"
    assert checks["claim_window"].outcome == "needs_review"


def test_future_invoice_and_document_gap_prevent_all_clear():
    checks = {r.rule_id: r for r in review_claim({"claim_records": [record()],
        "invoice_records": [record("primary_sales", invoice_no="INV1", invoice_date="2026-06-16")]})}
    assert checks["invoice_chronology"].outcome == "conflict"
    assert checks["required_evidence"].outcome == "needs_review"
    assert all(r.policy_reference and r.sources for r in checks.values())


def test_passing_record_screens_still_require_documents():
    sale = record("primary_sales", invoice_no="INV1", invoice_date="2026-06-01", invoiced_qty="10", free_qty="2")
    checks = review_claim({"claim_records": [record()], "invoice_records": [sale], "supply_candidates": [sale],
        "batch_records": [record("batch_master", expiry_date="2026-06-30")],
        "stockist_records": [record("stockist_master")], "sku_records": [record("sku_master", pts_inr="0.1")]})
    assert all(c.outcome == "pass" for c in checks if c.rule_id != "required_evidence")
    assert next(c for c in checks if c.rule_id == "required_evidence").outcome == "needs_review"
