"""Evidence integrity tests. Synthetic fixtures stay in pytest's temporary directory."""
import csv
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

import agent.graph as graph_module
from agent.evidence import EvidenceStore, EvidenceUnavailable
from agent.schemas import ClaimSearch
from app import app


@pytest.fixture
def bundle(tmp_path):
    identity = {"stockist_code": "STK1", "cnf_code": "CF1", "sku_code": "SKU1", "batch_no": "B1"}
    tables = {
        "sku_master": [{"sku_code": "SKU1", "pts_inr": "10"}],
        "batch_master": [{"batch_no": "B1", "sku_code": "SKU1"}],
        "stockist_master": [{"stockist_code": "STK1", "stockist_name": "Repeated display name"}],
        "primary_sales": [
            {**identity, "invoice_no": "INV1", "invoice_date": "2026-01-01"},
            {**identity, "stockist_code": "STK2", "invoice_no": "INV2", "invoice_date": "2026-01-02"},
        ],
        "expiry_claims": [
            {**identity, "claim_no": "CLM1", "claim_date": "2026-03-01", "credit_note_date": "", "original_invoice_ref": "INV1"},
            {**identity, "claim_no": "CLM0", "claim_date": "2026-02-01", "credit_note_date": "2026-02-15", "original_invoice_ref": ""},
            {**identity, "claim_no": "CLM2", "claim_date": "2026-04-01", "credit_note_date": "2026-04-15", "original_invoice_ref": ""},
            {**identity, "stockist_code": "STK2", "claim_no": "CLM3", "claim_date": "2026-02-01", "credit_note_date": "", "original_invoice_ref": ""},
        ],
    }

    def write_bundle():
        manifest = {"files": {}, "analysis_basis": "Synthetic test fixture; not company evidence"}
        for name, rows in tables.items():
            enriched = [{**row, "source_file": f"{name}.csv", "source_row": i,
                         "provisional_analysis_included": row.get("provisional_analysis_included", "true"),
                         "exact_duplicate_of_source_row": row.get("exact_duplicate_of_source_row", ""),
                         "normalized_duplicate_of_source_row": ""} for i, row in enumerate(rows, 2)]
            path = tmp_path / f"{name}.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(enriched[0]))
                writer.writeheader()
                writer.writerows(enriched)
            manifest["files"][name] = {"cleaned_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return EvidenceStore(tmp_path)

    return tmp_path, tables, write_bundle


def test_links_by_codes_preserves_rows_and_labels_later_history(bundle):
    _, _, build = bundle
    result = build().claim_evidence(" clm1 ")
    assert result["status"] == "evidence_retrieved"
    evidence = result["evidence"]
    assert evidence["claim_records"][0].source_row == 2
    assert evidence["invoice_records"][0].source_file == "primary_sales.csv"
    assert len(evidence["supply_candidates"]) == 1  # excludes another stockist
    assert {r.values["claim_no"] for r in evidence["related_claim_records"]} == {"CLM0", "CLM2"}
    assert result["data_snapshot"]["date_ranges"]["expiry_claims.claim_date"]["max"] == "2026-04-01"
    assert result["data_snapshot"]["date_ranges"]["expiry_claims.credit_note_date"]["max"] == "2026-04-15"
    assert any("earlier/later" in w for w in result["warnings"])


def test_exact_duplicate_rows_remain_visible_and_are_not_ambiguous(bundle):
    _, tables, build = bundle
    tables["expiry_claims"].append({**tables["expiry_claims"][0],
        "provisional_analysis_included": "false", "exact_duplicate_of_source_row": "2"})
    result = build().claim_evidence("CLM1")
    assert result["status"] == "evidence_retrieved"
    rows = result["evidence"]["claim_records"]
    assert len(rows) == 2 and rows[1].exact_duplicate_of_source_row == 2
    assert rows[1].provisional_analysis_included is False


def test_conflicting_claim_id_does_not_silently_pick_a_row(bundle):
    _, tables, build = bundle
    tables["expiry_claims"].append({**tables["expiry_claims"][0], "batch_no": "B2"})
    result = build().claim_evidence("CLM1")
    assert result["status"] == "needs_information"
    assert list(result["evidence"]) == ["claim_records"]


def test_history_search_spans_cfa_for_same_stockist_and_batch(bundle):
    _, tables, build = bundle
    tables["expiry_claims"][1]["cnf_code"] = "CF-OTHER"
    tables["expiry_claims"][1]["sku_code"] = "SKU-OTHER"
    result = build().claim_evidence("CLM1")
    assert "CLM0" in {r.values["claim_no"] for r in result["evidence"]["related_claim_records"]}


def test_search_by_invoice_and_batch_surfaces_exact_and_related_records(bundle):
    _, _, build = bundle
    result = build().search_claims(ClaimSearch(batch_no=" b1 ", original_invoice_ref=" inv1 "))
    assert result["status"] == "claim_search_complete"
    matches = result["claim_search"]["candidates"]
    assert {r["values"]["claim_no"] for r in matches} == {"CLM1", "CLM0", "CLM2"}
    for match in matches:
        values = match["values"]
        assert f"{values['claim_no']} (claim date: {values.get('claim_date') or 'not recorded'})" in result["message"]
    assert next(r for r in matches if r["values"]["claim_no"] == "CLM1")["match_basis"] == "invoice_and_batch"
    assert result["claim_search"]["invoice_identities"][0]["stockist_code"] == "STK1"
    assert result["evidence"]["matching_invoice_records"][0].source_row == 2


def test_product_tools_use_validated_store_and_preserve_provenance(bundle, monkeypatch):
    from agent import claim_tools
    _, _, build = bundle
    store = build()
    monkeypatch.setattr(claim_tools, "get_evidence_store", lambda: store)
    invoice = claim_tools.lookup_invoice.invoke({"invoice_ref": " inv1 ", "batch_no": "b1"})
    assert invoice["found"] and invoice["matching_invoice_records"][0]["source_row"] == 2
    assert not claim_tools.lookup_invoice.invoke({"invoice_ref": "INV1", "batch_no": "WRONG"})["found"]
    assert claim_tools.lookup_batch.invoke({"batch_no": "b1"})["sku_records"][0]["values"]["sku_code"] == "SKU1"
    found = claim_tools.find_existing_claims.invoke({"batch_no": "B1", "invoice_ref": "INV1"})
    assert len(found["claim_search"]["candidates"]) == 3
    invoice["matching_invoice_records"][0]["values"]["stockist_code"] = "CORRUPT"
    assert store.lookup_invoice("INV1", "B1")["matching_invoice_records"][0]["values"]["stockist_code"] == "STK1"


def test_name_search_preserves_ambiguity_and_uses_exact_name_only(bundle):
    _, tables, build = bundle
    tables["stockist_master"][0]["city"] = "First city"
    tables["stockist_master"].append({"stockist_code":"STK2", "stockist_name":"Repeated display name", "city":"Other city"})
    store = build()
    result = store.find_claims_by_stockist_name(" repeated DISPLAY name ", "B1")
    assert result["requires_stockist_confirmation"] and len(result["stockist_candidates"]) == 2
    for group in result["stockist_candidates"]:
        assert all(candidate["values"]["stockist_code"] == group["stockist"]["values"]["stockist_code"] for candidate in group["candidates"])
    assert store.find_claims_by_stockist_name("Repeated", "B1")["stockist_candidates"] == []
    assert all(not group["candidates"] for group in store.find_claims_by_stockist_name("Repeated display name", "UNKNOWN")["stockist_candidates"])


def test_batch_trace_preserves_repeats_and_detaches_cached_records(bundle):
    _, tables, build = bundle
    tables["primary_sales"].append({**tables["primary_sales"][0], "provisional_analysis_included":"false", "exact_duplicate_of_source_row":"2"})
    store = build()
    result = store.batch_intelligence(" b1 ")
    assert result["status"] == "batch_found"
    assert result["batch_summary"] == {"batch_no":"B1", "sales_rows":3, "included_sales_rows":2, "claim_rows":4, "included_claim_rows":4}
    assert len(result["evidence"]["sales_records"]) == 3
    assert result["evidence"]["sales_records"][1]["exact_duplicate_of_source_row"] == 2
    result["evidence"]["sales_records"][0]["values"]["stockist_code"] = "CORRUPTED"
    assert store.batch_intelligence("B1")["evidence"]["sales_records"][0]["values"]["stockist_code"] == "STK1"


def test_batch_trace_distinguishes_missing_master_from_no_records(bundle):
    _, tables, build = bundle
    tables["batch_master"][0]["batch_no"] = "MASTER-ONLY"
    store = build()
    orphan = store.batch_intelligence("B1")
    assert orphan["status"] == "batch_needs_review" and orphan["evidence"]["sales_records"]
    assert orphan["evidence"]["batch_records"] == []
    assert store.batch_intelligence("MISSING")["status"] == "batch_not_found"


def test_conflicting_batch_skus_do_not_select_verified_product(bundle):
    _, tables, build = bundle
    tables["primary_sales"][1]["sku_code"] = "OTHER-SKU"
    assert build().batch_intelligence("B1")["status"] == "batch_needs_review"


def test_batch_api_returns_complete_real_history_and_sources_without_model(monkeypatch):
    from pathlib import Path
    monkeypatch.setattr(graph_module, "get_llm", lambda: pytest.fail("No hosted model for batch history"))
    response = TestClient(app).post("/api/workflows/review",json={"mode":"batch","input_kind":"record","record_id":" a2530386 "})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "batch_found" and body["model_calls"] == 0 and body["checks"] == []
    assert body["executed_nodes"] == ["accept_request","retrieve_batch_evidence","format_response"]
    assert body["evidence"]["sku_records"][0]["values"]["sku_code"] == "PFL1303"
    root = Path(__file__).resolve().parents[2]
    with (root/"data-pack/data/primary_sales.csv").open(newline="",encoding="utf-8-sig") as handle:
        expected_count = sum(row["batch_no"].strip().upper() == "A2530386" for row in csv.DictReader(handle))
    assert body["batch_summary"]["sales_rows"] == expected_count == len(body["evidence"]["sales_records"])
    assert expected_count > 6  # old UI silently sampled only six rows
    claim = next(row for row in body["evidence"]["claim_records"] if row["values"]["claim_no"] == "CLM-2607-02943")
    assert claim["source_file"] == "expiry_claims.csv" and claim["source_row"] == 4010
    assert claim["values"]["credit_note_no"] == "CN/S02/2609/84578"
    missing = TestClient(app).post("/api/workflows/review",json={"mode":"batch","input_kind":"record","record_id":"MISSING-BATCH"})
    assert missing.status_code == 404 and missing.json()["status"] == "batch_not_found"


@pytest.mark.parametrize("batch_request",[
    {"mode":"batch","input_kind":"form","fields":{"batch_no":"B1"}},
    {"mode":"batch","input_kind":"record","record_id":" "},
    {"mode":"batch","input_kind":"email","email_text":"Find B1"},
])
def test_batch_api_rejects_unsupported_inputs(batch_request):
    assert TestClient(app).post("/api/workflows/review",json=batch_request).status_code == 422


def test_stock_extension_validates_its_manifest_and_detaches_source_rows(bundle):
    directory, _, build = bundle
    build()
    path=directory/'cnf_stock_snapshot.csv'
    row={'snapshot_date':'2026-09-30','cnf_code':'CF1','cnf_city':'Demo','sku_code':'SKU1','batch_no':'B1','expiry_date':'2028-09-30',
         'qty_on_hand_packs':'500','avg_monthly_outward_packs':'100','source_file':'cnf_stock_snapshot.csv','source_row':'2',
         'provisional_analysis_included':'true','exact_duplicate_of_source_row':'','normalized_duplicate_of_source_row':''}
    with path.open('w',newline='',encoding='utf-8') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(row));writer.writeheader();writer.writerow(row)
    manifest_path=directory/'manifest.json'
    manifest=json.loads(manifest_path.read_text())
    manifest['files']['cnf_stock_snapshot']={'cleaned_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    manifest_path.write_text(json.dumps(manifest))
    store=EvidenceStore(directory)
    result=store.stock_evidence()
    assert result['snapshot_date']=='2026-09-30' and result['evidence']['inventory_records'][0].source_row==2
    result['evidence']['inventory_records'][0].values['qty_on_hand_packs']='CORRUPTED'
    assert store.stock_evidence()['evidence']['inventory_records'][0].values['qty_on_hand_packs']=='500'
    path.write_text(path.read_text()+'\n')
    with pytest.raises(EvidenceUnavailable,match='Inventory bundle'):
        EvidenceStore(directory).stock_evidence()


@pytest.mark.parametrize("claimed,outcome", [("Oct-26", "match"), ("Oct 2026", "match"), ("Sep 2026", "conflict"), ("2026-10-30", "conflict"), ("10/11/2026", "needs_review")])
def test_expiry_comparison_uses_stated_precision(claimed, outcome):
    from agent.claim_tools import compare_expiry
    result = compare_expiry(claimed, {"batch_records": [{"provisional_analysis_included": True, "values": {"expiry_date": "2026-10-31"}}]})
    assert result["outcome"] == outcome
    assert result["claimed_text"] == claimed


def test_search_never_substitutes_another_stockist_or_guesses_batch(bundle):
    _, _, build = bundle
    store = build()
    wrong_identity = store.search_claims(ClaimSearch(batch_no="B1", original_invoice_ref="INV1", stockist_code="STK2"))
    assert wrong_identity["claim_search"]["candidates"] == []
    wrong_batch = store.search_claims(ClaimSearch(batch_no="BO", original_invoice_ref="INV1"))
    assert wrong_batch["claim_search"]["candidates"] == []
    assert wrong_batch["evidence"]["matching_invoice_records"] == []


def test_search_can_use_claim_register_even_when_invoice_archive_is_missing(bundle):
    _, tables, build = bundle
    tables["expiry_claims"][0]["original_invoice_ref"] = "INV-ARCHIVE"
    result = build().search_claims(ClaimSearch(batch_no="B1", original_invoice_ref="INV-ARCHIVE"))
    assert len(result["claim_search"]["candidates"]) == 1
    assert result["evidence"]["matching_invoice_records"] == []


def test_stockist_batch_search_and_exact_repeat_flags_preserve_cache(bundle):
    _, tables, build = bundle
    tables["expiry_claims"].append({**tables["expiry_claims"][0], "provisional_analysis_included":"false", "exact_duplicate_of_source_row":"2"})
    store = build()
    result = store.search_claims(ClaimSearch(batch_no="B1",stockist_code="STK1"))
    assert len(result["claim_search"]["candidates"]) == 3
    assert len(result["evidence"]["related_claim_records"]) == 4
    result["claim_search"]["candidates"][0]["values"]["claim_no"] = "CORRUPTED"
    assert store.claim_evidence("CLM1")["evidence"]["claim_records"][0].values["claim_no"] == "CLM1"


def test_users_resubmission_references_resolve_invoice_but_no_claim_in_extract(monkeypatch):
    monkeypatch.setattr(graph_module,"get_llm",lambda: pytest.fail("No model for history lookup"))
    response = TestClient(app).post("/api/workflows/review", json={
        "mode":"claims", "input_kind":"claim_search", "fields":{
            "original_invoice_ref":"INV/N02/2506/039882", "batch_no":"D2500228",
        },
    })
    assert response.status_code == 200
    body=response.json()
    assert body["status"] == "claim_search_complete" and body["model_calls"] == 0
    assert body["checks"] == []
    assert body["claim_search"]["candidates"] == []
    assert body["claim_search"]["invoice_identities"] == [{"stockist_code":"STK0043","cnf_code":"CF-N02","sku_code":"PFL1002","batch_no":"D2500228"}]
    assert body["evidence"]["matching_invoice_records"][0]["source_row"] == 44141
    assert body["evidence"]["sku_records"][0]["values"]["pack"] == "Strip of 6"


def test_missing_reference_and_missing_invoice_do_not_invent_evidence(bundle):
    _, tables, build = bundle
    tables["expiry_claims"][0]["original_invoice_ref"] = ""
    store = build()
    assert store.claim_evidence("CLM1")["evidence"]["invoice_records"] == []
    missing = store.claim_evidence("CLM-UNKNOWN")
    assert missing["status"] == "record_not_found"
    assert missing["evidence"]["claim_records"] == []


def test_responses_cannot_mutate_cached_records(bundle):
    _, _, build = bundle
    store = build()
    first = store.claim_evidence("CLM1")
    first["evidence"]["claim_records"][0].values["batch_no"] = "CORRUPTED"
    first["data_snapshot"]["cleaned_sha256"].clear()
    second = store.claim_evidence("CLM1")
    assert second["evidence"]["claim_records"][0].values["batch_no"] == "B1"
    assert len(second["data_snapshot"]["cleaned_sha256"]) == 5


def test_manifest_mismatch_fails_closed(bundle):
    directory, _, build = bundle
    build()
    with (directory / "primary_sales.csv").open("a") as handle:
        handle.write("unexpected change")
    with pytest.raises(EvidenceUnavailable):
        EvidenceStore(directory)


def test_unavailable_bundle_returns_503(monkeypatch):
    def unavailable():
        raise EvidenceUnavailable("Evidence unavailable")
    monkeypatch.setattr(graph_module, "get_evidence_store", unavailable)
    response = TestClient(app).post("/api/workflows/review", json={
        "mode": "claims", "input_kind": "record", "record_id": "CLM1",
    })
    assert response.status_code == 503


def test_known_company_claim_has_source_rows_and_related_credit(monkeypatch):
    def unexpected_model():
        pytest.fail("Record evidence must not call a model")
    monkeypatch.setattr(graph_module, "get_llm", unexpected_model)
    response = TestClient(app).post("/api/workflows/review", json={
        "mode": "claims", "input_kind": "record", "record_id": "clm-2605-04488",
    })
    assert response.status_code == 200
    result = response.json()
    assert result["status"] in {"needs_information", "potential_conflict"} and result["model_calls"] == 0
    assert "screen_claim" in result["executed_nodes"]
    checks = {c["rule_id"]: c for c in result["checks"]}
    assert checks["prior_claim_search"]["outcome"] == "needs_review"
    assert checks["invoice_identity"]["outcome"] == "needs_review"
    assert checks["pts_valuation"]["calculations"]["reconstructed_claim_value_inr"] == "26846.4"
    record = result["evidence"]["claim_records"][0]
    assert record["source_row"] == 3596
    assert record["values"]["qty_claimed"] == "272"
    assert result["evidence"]["invoice_records"] == []
    earlier = [r for r in result["evidence"]["related_claim_records"] if r["values"]["claim_no"] == "CLM-2603-01616"]
    assert earlier[0]["source_row"] == 3269
    assert earlier[0]["values"]["credit_note_no"] == "CN/N01/2604/17941"
    missing = TestClient(app).post("/api/workflows/review", json={
        "mode": "claims", "input_kind": "record", "record_id": "TEST-UNKNOWN-CLAIM",
    })
    assert missing.status_code == 404
