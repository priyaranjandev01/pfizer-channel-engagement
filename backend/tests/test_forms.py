"""Structured requests are assertions; synthetic submissions never enter source CSVs."""
import hashlib
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import agent.graph as graph_module
from agent.evidence import get_evidence_store
from app import app


@pytest.fixture
def client(monkeypatch):
    def unexpected_model():
        pytest.fail("Structured claim forms must not call a model")
    monkeypatch.setattr(graph_module, "get_llm", unexpected_model)
    return TestClient(app)


@pytest.fixture
def fields():
    # Values based on the supplied case, submitted as an unverified form.
    return {
        "stockist_code": "STK0025", "cnf_code": "CF-N01", "sku_code": "PFL1401",
        "batch_no": "F2440122", "claim_date": "2026-05-12", "claim_type": "Near expiry",
        "qty_claimed": 272, "quantity_unit": "packs", "expiry_date_as_claimed": "2026-05-31",
        "claim_value_inr": "26846.40", "original_invoice_ref": "",
    }


def submit(client, fields):
    return client.post("/api/workflows/review", json={"mode": "claims", "input_kind": "form", "fields": fields})


def checks(body):
    return {c["rule_id"]: c for c in body["checks"]}


def test_form_runs_same_graph_and_separates_assertions_from_csv_evidence(client, fields):
    response = submit(client, fields)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "needs_information" and body["model_calls"] == 0
    assert body["executed_nodes"] == ["accept_request", "retrieve_claim_evidence", "screen_claim", "format_response"]
    assert body["submitted_claim"]["values"]["qty_claimed"] == "272"
    assert "claim_records" not in body["evidence"]  # form is not a fabricated CSV row
    result = checks(body)
    assert result["pts_valuation"]["calculations"]["reconstructed_claim_value_inr"] == "26846.4"
    assert result["invoice_identity"]["outcome"] == "needs_review"
    assert result["prior_claim_search"]["outcome"] == "needs_review"
    assert result["required_evidence"]["outcome"] == "needs_review"
    references = [r for c in body["checks"] for r in c["sources"]]
    assert any(r["source_kind"] == "csv" for r in references)
    form_refs = [r for r in references if r["source_kind"] == "user_form"]
    assert form_refs and all(r["source_file"] is None and r["source_row"] is None for r in form_refs)
    assert all(r["source_row"] >= 2 for rows in body["evidence"].values() for r in rows)


def test_quantity_edit_recomputes_without_altering_original_or_cleaned_claims(client, fields):
    root = Path(__file__).resolve().parents[2]
    paths = [root / "data-pack/data/expiry_claims.csv", root / "discovery/cleaned/expiry_claims.csv"]
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    fields["qty_claimed"] = 2458  # one pack above the observed 2457-pack case history
    result = checks(submit(client, fields).json())
    assert result["quantity_ceiling"]["outcome"] == "conflict"
    assert result["quantity_ceiling"]["calculations"]["excess_over_observed_packs"] == "1"
    assert before == [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    recorded = get_evidence_store().claim_evidence("CLM-2605-04488")["evidence"]["claim_records"][0]
    assert recorded.values["qty_claimed"] == "272"


def test_existing_number_is_not_hidden_or_loaded_over_changed_fields(client, fields):
    fields.update(claim_no="clm-2605-04488", qty_claimed=273)
    body = submit(client, fields).json()
    assert body["submitted_claim"]["values"]["qty_claimed"] == "273"
    registered = body["evidence"]["claim_number_records"]
    assert registered[0]["values"]["qty_claimed"] == "272"
    assert checks(body)["claim_number_search"]["outcome"] == "needs_review"
    assert any(r["values"]["claim_no"] == "CLM-2605-04488" for r in body["evidence"]["related_claim_records"])


def test_unknown_batch_is_not_auto_corrected_and_independent_checks_still_run(client, fields):
    fields["batch_no"] = "F244O122"
    body = submit(client, fields).json()
    assert body["submitted_claim"]["values"]["batch_no"] == "F244O122"
    assert body["evidence"]["batch_records"] == []
    assert checks(body)["batch_identity"]["outcome"] == "needs_review"
    assert checks(body)["claim_window"]["outcome"] == "needs_review"
    assert checks(body)["pts_valuation"]["outcome"] == "pass"


def test_missing_optional_fields_remain_unknown_not_imputed(client, fields):
    for key in ("claim_value_inr", "expiry_date_as_claimed", "original_invoice_ref"):
        fields.pop(key)
    body = submit(client, fields).json()
    assert all(key not in body["submitted_claim"]["values"] for key in ("claim_value_inr", "expiry_date_as_claimed", "original_invoice_ref"))
    assert checks(body)["expiry_identity"]["outcome"] == "needs_review"
    assert checks(body)["pts_valuation"]["outcome"] == "needs_review"
    assert checks(body)["claim_window"]["outcome"] == "pass"  # authoritative master expiry


def test_codes_trim_and_case_only_and_unknown_stockist_not_resolved_by_name(client, fields):
    fields.update(stockist_code=" stk0025 ", batch_no=" f2440122 ")
    assert submit(client, fields).json()["submitted_claim"]["values"]["stockist_code"] == "STK0025"
    fields["stockist_code"] = "UNKNOWN-STOCKIST"
    body = submit(client, fields).json()
    assert body["evidence"]["stockist_records"] == []
    assert checks(body)["stockist_identity"]["outcome"] == "needs_review"
    assert body["evidence"]["supply_candidates"] == []


@pytest.mark.parametrize("key,value", [
    ("qty_claimed", 0), ("qty_claimed", -1), ("qty_claimed", 1.5), ("qty_claimed", True), ("qty_claimed", "272"),
    ("claim_date", "12-05-2026"), ("claim_date", "2026-02-30"), ("claim_date", 1778544000),
    ("expiry_date_as_claimed", "May 2026"), ("batch_no", " "), ("stockist_code", None),
    ("quantity_unit", "strips"), ("claim_type", "LBE"), ("claim_value_inr", "NaN"),
    ("claim_value_inr", "-1"), ("claim_value_inr", True), ("claim_value_inr", "1.001"),
    ("approve", True), ("status", "Approved"), ("source_row", 3596), ("stockist_name", "Trusted name"),
    ("lines", []),
])
def test_invalid_or_authority_claiming_fields_are_rejected(client, fields, key, value):
    fields[key] = value
    assert submit(client, fields).status_code == 422


def test_required_identity_is_rejected_before_data_access(client, fields, monkeypatch):
    fields.pop("sku_code")
    monkeypatch.setattr(graph_module, "get_evidence_store", lambda: pytest.fail("Invalid form should not reach lookup"))
    assert submit(client, fields).status_code == 422


def test_matching_invoice_can_be_checked_and_wrong_stockist_cannot_reuse_it(client, fields):
    known = get_evidence_store().claim_evidence("CLM-2605-04488")["evidence"]["supply_candidates"]
    row = next(r for r in known if r.values["invoice_date"] <= fields["claim_date"])
    fields["original_invoice_ref"] = row.values["invoice_no"]
    first = submit(client, fields).json()
    assert checks(first)["invoice_identity"]["outcome"] == "pass"
    fields["stockist_code"] = "STK0143"
    second = submit(client, fields).json()
    assert checks(second)["invoice_identity"]["outcome"] == "conflict"
    assert second["status"] == "potential_conflict"


def test_form_and_register_route_share_numeric_rules(client, fields):
    form = checks(submit(client, fields).json())
    registered = client.post("/api/workflows/review", json={
        "mode": "claims", "input_kind": "record", "record_id": "CLM-2605-04488",
    })
    original = checks(registered.json())
    for rule in ("quantity_ceiling", "claim_window", "pts_valuation"):
        # Preserve submitted precision (26846.40) while comparing monetary values.
        assert {k: Decimal(v) for k, v in form[rule]["calculations"].items()} == {
            k: Decimal(v) for k, v in original[rule]["calculations"].items()
        }
        assert form[rule]["outcome"] == original[rule]["outcome"]
