"""Allowlisted read-only product tools; the legacy demo's tools remain separate.

Email enrichment calls these after local quote validation and keeps CSVs local.
Chat may send compact, labelled tool results to the hosted explanation model.
No arbitrary query, file access or approval operation is exposed.
"""
from langchain_core.tools import tool
import re
from datetime import datetime

from agent.evidence import get_evidence_store
from agent.schemas import ClaimSearch
from agent.schemas import StockOptions, SchemeForm


@tool
def lookup_invoice(invoice_ref: str, batch_no: str) -> dict:
    """Find exact invoice and batch rows with billing identity, quantities and provenance."""
    return get_evidence_store().lookup_invoice(invoice_ref, batch_no)


@tool
def lookup_batch(batch_no: str) -> dict:
    """Find exact batch master dates and SKU pack definitions with original source rows."""
    return get_evidence_store().lookup_batch(batch_no)


@tool
def find_purchase_candidates(product_text: str, purchase_month: str,
                             stockist_code: str | None = None, stockist_name: str | None = None) -> dict:
    """Find possible invoice/batch purchases using literal product and YYYY-MM hints; requires human goods/identity confirmation."""
    return get_evidence_store().find_purchase_candidates(product_text, purchase_month, stockist_code, stockist_name)


@tool
def find_existing_claims(batch_no: str, invoice_ref: str | None = None, stockist_code: str | None = None) -> dict:
    """Find claim IDs, dates, status and evidence using batch plus invoice or stockist; never approve."""
    result = get_evidence_store().search_claims(ClaimSearch(
        batch_no=batch_no, original_invoice_ref=invoice_ref, stockist_code=stockist_code))
    return {key: result[key] for key in ("message", "claim_search", "evidence", "data_snapshot", "warnings")}


@tool
def lookup_claim_status(claim_no: str) -> dict:
    """Read a claim's recorded status and dates by exact ID; no audit or credit action."""
    result = get_evidence_store().claim_evidence(claim_no)
    records = result["evidence"]["claim_records"]
    included = [r for r in records if r.provisional_analysis_included]
    return {"claim_no": claim_no.strip().upper(), "found": bool(records),
            "ambiguous": bool(records) and len(included) != 1,
            "records": [r.model_dump() for r in records], "data_snapshot": result["data_snapshot"]}


@tool
def find_claims_by_stockist_name(stockist_name: str, batch_no: str) -> dict:
    """Find exact-name stockist candidates and their batch claims; human identity confirmation required."""
    return get_evidence_store().find_claims_by_stockist_name(stockist_name, batch_no)


@tool
def get_batch_intelligence(batch_no: str) -> dict:
    """Trace exact batch product/expiry, all observed supply and related claims with original source rows."""
    return get_evidence_store().batch_intelligence(batch_no)


@tool
def get_stock_allocation(snapshot_date: str | None = None, excess_cover_months: str = "2", near_expiry_days: int = 180) -> dict:
    """Screen a dated inventory snapshot and propose evidence-backed CDC scenarios for human review only."""
    from agent.rules import review_stock_snapshot
    options = StockOptions(snapshot_date=snapshot_date, excess_cover_months=excess_cover_months, near_expiry_days=near_expiry_days)
    evidence = get_evidence_store().stock_evidence(options.snapshot_date.isoformat() if options.snapshot_date else None)
    return review_stock_snapshot(evidence, options)


@tool
def review_scheme(scheme_code: str, stockist_code: str, sku_code: str, invoice_date: str, paid_packs: int, proposed_free_packs: int | None = None) -> dict:
    """Check a proposed scheme order against registered terms and observed purchase history; never approve."""
    from agent.rules import review_scheme_order
    form = SchemeForm(scheme_code=scheme_code,stockist_code=stockist_code,sku_code=sku_code,
                      invoice_date=invoice_date,paid_packs=paid_packs,proposed_free_packs=proposed_free_packs)
    return review_scheme_order(get_evidence_store().scheme_evidence(form),form)


@tool
def get_overview() -> dict:
    """Summarize shared stock rules, recorded claim statuses and registered schemes; zero model calls."""
    store = get_evidence_store()
    stock = get_stock_allocation.invoke({})
    if stock["status"] != "stock_review_ready":
        from agent.evidence import EvidenceUnavailable
        raise EvidenceUnavailable("No usable inventory date is available for the overview.")
    catalog = store.scheme_catalog()
    snapshot_date = stock["stock_review"]["snapshot_date"]
    trend = store.return_rate_trend()
    from agent.rules import overview_reporting_periods
    return {"model_calls":0,"stock":stock,"claims":store.claim_register_summary(),"return_rate":trend,
        "reporting_periods":overview_reporting_periods(trend),
        "schemes":{"registered_count":len(catalog["schemes"]),
            "valid_on_stock_date":[s for s in catalog["schemes"] if s["valid_from"]<=snapshot_date<=s["valid_to"]],
            "policy_source":catalog["policy_source"],
            "note":"Registered terms are not order eligibility or documentary approval. Review a proposed order in Scheme Review."}}


@tool
def get_savings_opportunities() -> dict:
    """Read evidence-backed financial opportunities; never combine estimates into confirmed savings."""
    return get_evidence_store().savings_opportunities()


@tool
def review_existing_claim(claim_no: str) -> dict:
    """Run the existing Python claim audit by exact recorded claim ID; never approve or issue credit."""
    from agent.graph import run_workflow
    from agent.schemas import WorkflowRequest
    return run_workflow(WorkflowRequest(mode="claims",input_kind="record",record_id=claim_no)).model_dump(mode="json")


@tool
def get_registered_schemes(scheme_code: str | None = None) -> dict:
    """Read circular terms, optionally for an exact scheme code. No proposed order fields are needed; registration is not approval."""
    catalog = get_evidence_store().scheme_catalog()
    if scheme_code:
        catalog = {**catalog, "schemes": [s for s in catalog["schemes"]
                   if s["scheme_code"] == scheme_code.strip().upper()],
                   "requested_scheme_code": scheme_code.strip().upper()}
    return catalog


CLAIM_TOOLS = [lookup_invoice, lookup_batch, find_existing_claims, lookup_claim_status, find_claims_by_stockist_name, get_batch_intelligence, get_stock_allocation, review_scheme, get_overview, get_savings_opportunities, review_existing_claim, get_registered_schemes]


def compare_expiry(claimed: str, batch_result: dict) -> dict:
    """Compare a literal full date or month, without inventing a claimed expiry day."""
    rows = [r for r in batch_result["batch_records"] if r["provisional_analysis_included"]]
    dates = sorted({r["values"].get("expiry_date", "") for r in rows} - {""})
    result = {"claimed_text": claimed, "recorded_expiry_dates": dates,
              "outcome": "needs_review", "message": "Expiry could not be compared unambiguously; confirm the claimed date or month."}
    if len(dates) != 1:
        return result
    from agent.extraction import normalized_date
    full_date = normalized_date(claimed)
    month = None
    for pattern in ("%b-%y", "%b-%Y", "%b %Y", "%B %Y", "%m/%Y"):
        try:
            if re.fullmatch(r"[A-Za-z]+[- ]\d{2,4}|\d{2}/\d{4}", claimed):
                month = datetime.strptime(claimed, pattern).strftime("%Y-%m")
                break
        except ValueError:
            pass
    if full_date or month:
        matches = full_date == dates[0] if full_date else month == dates[0][:7]
        result.update(outcome="match" if matches else "conflict",
                      message=("Claimed expiry matches the batch master" if matches else "Claimed expiry differs from the batch master")
                      + (" at month precision. No claimed expiry day was inferred." if month and not full_date else "."))
    return result


def invoice_identity_suggestion(invoice_result: dict, batch_result: dict, fields: dict) -> dict:
    """Resolve code identity across split invoice rows; never overwrite email assertions."""
    rows = [r for r in invoice_result.get('matching_invoice_records', []) if r['provisional_analysis_included']]
    keys = ('stockist_code', 'cnf_code', 'sku_code')
    identities = {tuple(r['values'].get(k, '') for k in keys) for r in rows}
    batches = [r for r in batch_result.get('batch_records', []) if r['provisional_analysis_included']]
    identity = dict(zip(keys, next(iter(identities)))) if len(identities) == 1 else None
    usable = bool(identity and all(identity.values()) and len(batches) == 1
                  and batches[0]['values'].get('sku_code') == identity['sku_code'])
    return {'status': 'unique' if usable else 'needs_review', 'identity': identity if usable else None,
            'invoice_ref': fields.get('original_invoice_ref'), 'batch_no': fields.get('batch_no'),
            'field_conflicts': [k for k in keys if usable and fields.get(k) and fields[k] != identity[k]],
            'matching_rows': rows, 'batch_records': batches,
            'message': 'Invoice rows agree on these codes and the batch master agrees on the SKU. Confirm the customer before using the identity; sender authentication and claim approval are separate.' if usable else
                       'Invoice or batch identity is missing or ambiguous. Reconcile the records before using codes.'}


def enrich_email_report(report, sender_name: str | None = None):
    """Bounded controller dispatch: status-only requests use one exact-ID lookup."""
    from agent.evidence import EvidenceUnavailable
    report = report.model_copy(deep=True)
    if report.state != "ready":
        return report
    for line, quoted in zip(report.prepared_lines, report.extraction.lines):
        fields = line.fields
        batch = fields.get("batch_no")
        results = line.tool_results
        try:
            if line.request_type not in {"new_claim", "status_enquiry", "resubmission"}:
                results["routing"] = {"message": "This item needs a separate response or clarification. No claim audit has run.", "request_type": line.request_type}
                continue
            if fields.get("claim_no") and line.request_type in {"status_enquiry", "resubmission"}:
                results["lookup_claim_status"] = lookup_claim_status.invoke({"claim_no": fields["claim_no"]})
                continue
            if not batch:
                if fields.get('product_text') and fields.get('purchase_month'):
                    results['purchase_candidates'] = find_purchase_candidates.invoke({
                        'product_text': fields['product_text'], 'purchase_month': fields['purchase_month'],
                        'stockist_code': fields.get('stockist_code'), 'stockist_name': sender_name})
                continue
            results["lookup_batch"] = lookup_batch.invoke({"batch_no": batch})
            if fields.get("original_invoice_ref"):
                results["lookup_invoice"] = lookup_invoice.invoke({"invoice_ref": fields["original_invoice_ref"], "batch_no": batch})
                results['invoice_identity'] = invoice_identity_suggestion(results['lookup_invoice'], results['lookup_batch'], fields)
            if fields.get("original_invoice_ref") or fields.get("stockist_code"):
                results["find_existing_claims"] = find_existing_claims.invoke({"batch_no": batch,
                    "invoice_ref": fields.get("original_invoice_ref"), "stockist_code": fields.get("stockist_code")})
            elif sender_name:
                results["find_claims_by_name"] = find_claims_by_stockist_name.invoke({"stockist_name": sender_name, "batch_no": batch})
            if quoted.expiry_date_as_claimed:
                results["expiry_comparison"] = compare_expiry(quoted.expiry_date_as_claimed.text.strip(), results["lookup_batch"])
        except EvidenceUnavailable:
            results["error"] = "Source evidence is unavailable. No master facts or policy approval can be established; retry after restoring the validated data bundle."
    return report
