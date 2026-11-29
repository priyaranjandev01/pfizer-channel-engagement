"""Deterministic claim and inventory screens, not credit or movement authorization.

Dates use the recorded claim_date provisionally. Missing records are evidence gaps;
observed-supply conflicts are not proof of excess payment in a complete ledger.
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from agent.schemas import ClaimAssessment, EvidenceReference, RuleCheck, SourceRecord, SubmittedClaim

ClaimRecord = SourceRecord | SubmittedClaim

POLICY = "CO-POL-014 (case policy and dated version history)"
RECEIPT_ASSUMPTION = "Recorded claim_date is a provisional receipt-date proxy; confirm the controlling receipt timestamp."
SUPPLY_ASSUMPTION = "Provisional raw-exact-repeat exclusion; supplied extract may omit earlier invoices. Prior credits are not subtracted without agreed cumulative-quantity rules."


def parsed_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value or "")
    except (ValueError, TypeError):
        return None


def number(value: str | None, *, whole: bool = False) -> Decimal | None:
    try:
        result = Decimal(value or "")
        if not result.is_finite() or result < 0 or (whole and result != result.to_integral_value()):
            return None
        return result
    except (InvalidOperation, ValueError, TypeError):
        return None


def reference(record: ClaimRecord) -> EvidenceReference:
    if isinstance(record, SubmittedClaim):
        return EvidenceReference(source_kind="user_form", input_reference="fields")
    return EvidenceReference(source_file=record.source_file, source_row=record.source_row)


def check(rule_id, outcome, message, clause, records=(), calculations=None, assumptions=()):
    return RuleCheck(
        rule_id=rule_id, outcome=outcome, message=message,
        policy_reference=f"{POLICY} {clause}",
        sources=[reference(r) for r in records],
        calculations=calculations or {}, assumptions=list(assumptions),
    )


def claim_window(claim_type: str, claim_date: str, expiry_date: str = "", invoice_date: str = "") -> RuleCheck:
    kind = claim_type.strip().casefold()
    received = parsed_date(claim_date)
    expiry_based = kind in {"near expiry", "expired"}
    anchor = parsed_date(expiry_date if expiry_based else invoice_date)
    if kind not in {"near expiry", "expired", "breakage in transit", "short supply"} or not received or not anchor:
        return check("claim_window", "needs_review", "Supported claim type and authoritative anchor dates are required.", "§5.2")
    if received < date(2024, 4, 1):
        return check("claim_window", "needs_review", "Obtain the policy applicable before 1 April 2024.", "version history; §5.2")
    days = (received - anchor).days
    calculations = {"days_from_anchor": str(days)}
    if expiry_based and days == 0:
        return check("claim_window", "needs_review", "Expiry day lies in both written windows; confirm category. Do not reject solely for this overlap.", "§5.2", calculations=calculations, assumptions=[RECEIPT_ASSUMPTION])
    lower, upper = (-90, 0) if kind == "near expiry" else (0, 90) if kind == "expired" else (0, 7)
    inside = lower <= days <= upper
    return check("claim_window", "pass" if inside else "conflict",
                 "Recorded dates fall inside the applicable window, subject to receipt-date confirmation." if inside else "Recorded dates fall outside the applicable window; confirm receipt date before a policy decision.",
                 "§5.2", calculations=calculations, assumptions=[RECEIPT_ASSUMPTION])


def invoice_identity(claim: ClaimRecord, rows: list[SourceRecord]) -> RuleCheck:
    values = claim.values
    if not values.get("original_invoice_ref"):
        effective = parsed_date(values.get("claim_date"))
        route = "Obtain the batch purchase ledger and written Area Manager approval." if effective and effective >= date(2025, 4, 1) else "Missing-invoice exception began 1 April 2025; confirm dated applicability before using it."
        return check("invoice_identity", "needs_review", route, "§§5.3–5.4; version history", [claim])
    if not rows:
        return check("invoice_identity", "needs_review", "Referenced invoice not found in supplied extract. Obtain the invoice or applicable ledger/approval evidence.", "§§5.3–5.4", [claim])
    keys = ("stockist_code", "cnf_code", "sku_code", "batch_no")
    matches = [r for r in rows if r.provisional_analysis_included and r.values.get("invoice_no") == values["original_invoice_ref"] and all(values.get(k) and r.values.get(k) == values[k] for k in keys)]
    if not matches:
        return check("invoice_identity", "conflict", "Referenced invoice has no provisionally included row matching stockist, original billing C&F, SKU and batch.", "§§5.1, 5.3; §8.3", [claim, *rows])
    return check("invoice_identity", "pass", "Invoice reference contains matching stockist, billing C&F, SKU and batch; chronology and quantity are checked separately.", "§§5.1, 5.3; §8.3", [claim, *matches])


def observed_quantity(claim: ClaimRecord, rows: list[SourceRecord]) -> RuleCheck:
    claimed = number(claim.values.get("qty_claimed"), whole=True)
    received = parsed_date(claim.values.get("claim_date"))
    if not claimed or not received:
        return check("quantity_ceiling", "needs_review", "A positive whole-pack claim quantity and valid date are required.", "§5.5", [claim])
    eligible = []
    uncertain = []
    keys = ("stockist_code", "cnf_code", "sku_code", "batch_no")
    for row in rows:
        if not row.provisional_analysis_included or not all(claim.values.get(k) and row.values.get(k) == claim.values[k] for k in keys):
            continue
        supplied_on = parsed_date(row.values.get("invoice_date"))
        if supplied_on and supplied_on > received:
            continue
        paid, free = number(row.values.get("invoiced_qty"), whole=True), number(row.values.get("free_qty"), whole=True)
        if not supplied_on or paid is None or free is None or row.normalized_duplicate_of_source_row:
            uncertain.append(row)
        else:
            eligible.append((row, paid + free))
    total = sum((qty for _, qty in eligible), Decimal(0))
    calculations = {"claimed_packs": str(claimed), "observed_paid_plus_free_packs": str(total)}
    sources = [claim, *[r for r, _ in eligible], *uncertain]
    if uncertain or total == 0:
        return check("quantity_ceiling", "needs_review", "Incomplete, ambiguous or no positive observed prior supply; obtain batch purchase/supply evidence.", "§5.5", sources, calculations, [SUPPLY_ASSUMPTION])
    exceeds = claimed > total
    calculations["excess_over_observed_packs"] = str(max(claimed - total, Decimal(0)))
    return check("quantity_ceiling", "conflict" if exceeds else "pass",
                 "Claim exceeds observed prior paid plus free packs; reconcile full supply history." if exceeds else "Claim does not exceed observed prior paid plus free packs. This does not establish remaining entitlement after earlier returns.",
                 "§5.5", sources, calculations, [SUPPLY_ASSUMPTION, RECEIPT_ASSUMPTION])


def prior_claims(claim: ClaimRecord, rows: list[SourceRecord]) -> RuleCheck:
    received = parsed_date(claim.values.get("claim_date"))
    keys = ("stockist_code", "batch_no")
    if not received or not all(claim.values.get(k) for k in keys):
        return check("prior_claim_search", "needs_review", "Stockist, batch and claim date are required for earlier-claim search.", "§5.6", [claim])
    prior = []
    undated = []
    for row in rows:
        same_record = isinstance(claim, SourceRecord) and row.values.get("claim_no") == claim.values.get("claim_no")
        if not row.provisional_analysis_included or same_record or not all(row.values.get(k) == claim.values[k] for k in keys):
            continue
        recorded = parsed_date(row.values.get("claim_date"))
        if not recorded:
            undated.append(row)
        elif recorded <= received:
            prior.append(row)
    return check("prior_claim_search", "needs_review" if prior or undated else "pass",
                 "Earlier/same-day claims or undated related records require partial-return, credit-date and reversal review. They do not prove duplicate payment." if prior or undated else "No earlier/same-day claim found in the supplied stockist/batch extract; coverage may be incomplete.",
                 "§5.6", [claim, *prior, *undated], {"earlier_or_same_day_records": str(len(prior))})


def pts_valuation(claim: ClaimRecord, skus: list[SourceRecord]) -> RuleCheck:
    included = [r for r in skus if r.provisional_analysis_included and r.values.get("sku_code") == claim.values.get("sku_code")]
    qty = number(claim.values.get("qty_claimed"), whole=True)
    price = number(included[0].values.get("pts_inr")) if len(included) == 1 else None
    if not qty or not price:
        return check("pts_valuation", "needs_review", "Positive whole-pack quantity and unique matching master PTS are required.", "§5.7", [claim, *included])
    value = qty * price
    calculations = {"case_master_pts_inr": str(price), "reconstructed_claim_value_inr": str(value)}
    recorded = number(claim.values.get("claim_value_inr"))
    assumptions = ["Assignment convention uses supplied master PTS; historical claim-date prices are unavailable. Exact Decimal multiplication, no invented rounding or historical price."]
    if recorded is None:
        return check("pts_valuation", "needs_review", "Claim amount missing or invalid; reconstructed value is separate from recorded credit and is not a payable amount.", "§5.7", [claim, *included], calculations, assumptions)
    calculations["recorded_claim_value_inr"] = str(recorded)
    calculations["recorded_minus_reconstructed_inr"] = str(recorded - value)
    return check("pts_valuation", "pass" if recorded == value else "conflict",
                 "Recorded claim amount matches case-master PTS valuation." if recorded == value else "Recorded claim amount differs from case-master reconstruction; reconcile prices and quantity. This is not an overpayment finding.",
                 "§5.7", [claim, *included], calculations, assumptions)


def review_claim(evidence: dict[str, list[SourceRecord]], submitted_claim: SubmittedClaim | None = None) -> list[RuleCheck]:
    if submitted_claim is None:
        claims = [r for r in evidence.get("claim_records", []) if r.provisional_analysis_included]
        if len(claims) != 1:
            return []
        claim = claims[0]
    else:
        claim = submitted_claim
    batches = [r for r in evidence.get("batch_records", []) if r.provisional_analysis_included]
    invoices = evidence.get("invoice_records", [])
    batch = batches[0] if len(batches) == 1 else None
    checks = [invoice_identity(claim, invoices)]
    if submitted_claim is not None:
        registered = evidence.get("claim_number_records", [])
        checks.append(check("claim_number_search", "needs_review" if registered else "pass",
                            "Submitted claim number already exists in the extract. Review existing status/resubmission and credits before further action; this does not create or replace a claim." if registered else "Submitted claim number is absent or not found in the extract; this does not reserve a number or establish that the claim is new.",
                            "§5.6", [claim, *registered]))
    stockists = [r for r in evidence.get("stockist_records", []) if r.provisional_analysis_included and claim.values.get("stockist_code") and r.values.get("stockist_code") == claim.values["stockist_code"]]
    checks.append(check("stockist_identity", "pass" if len(stockists) == 1 else "needs_review",
                        "Stockist code resolves uniquely in the supplied master; current appointment/licence validity and historical assignment are not established." if len(stockists) == 1 else "Unique stockist master record is required; repeated display names cannot establish identity.",
                        "scope; §8.3", [claim, *stockists]))
    if batch is None:
        checks.append(check("batch_identity", "needs_review", "Unique master batch not found; do not infer batch or use claimed expiry as verified master expiry.", "§5.3", [claim, *batches]))
    else:
        matches = bool(claim.values.get("sku_code")) and batch.values.get("sku_code") == claim.values["sku_code"]
        checks.append(check("batch_identity", "pass" if matches else "conflict", "Master batch SKU matches claim." if matches else "Master batch SKU differs from claim SKU.", "§5.3", [claim, batch]))
        expiry_claimed = parsed_date(claim.values.get("expiry_date_as_claimed"))
        master_expiry = parsed_date(batch.values.get("expiry_date"))
        checks.append(check("expiry_identity", "needs_review" if not expiry_claimed or not master_expiry else "pass" if expiry_claimed == master_expiry else "conflict",
                            "Compare claimed expiry with the master batch expiry; missing or differing dates require review.", "§5.3", [claim, batch]))
    # Invoice-date anchoring requires matching identities AND a single date.
    keys = ("stockist_code", "cnf_code", "sku_code", "batch_no")
    matching = [r for r in invoices if r.provisional_analysis_included and claim.values.get("original_invoice_ref") and r.values.get("invoice_no") == claim.values["original_invoice_ref"] and all(claim.values.get(k) and r.values.get(k) == claim.values[k] for k in keys)]
    dates = {r.values.get("invoice_date", "") for r in matching}
    invoice_date = next(iter(dates)) if len(dates) == 1 else ""
    supplied_on = parsed_date(invoice_date)
    claimed_on = parsed_date(claim.values.get("claim_date"))
    checks.append(check("invoice_chronology", "needs_review" if not supplied_on or not claimed_on else "conflict" if supplied_on > claimed_on else "pass",
                        "A uniquely dated matching invoice must precede or coincide with the recorded claim date; missing/ambiguous dates require reconciliation.",
                        "§§5.3, 5.5", [claim, *matching], assumptions=[RECEIPT_ASSUMPTION]))
    valid_batch = batch is not None and batch.values.get("sku_code") == claim.values.get("sku_code")
    window = claim_window(claim.values.get("claim_type", ""), claim.values.get("claim_date", ""), batch.values.get("expiry_date", "") if valid_batch else "", invoice_date)
    window.sources = [reference(r) for r in [claim, *([batch] if valid_batch else []), *matching]]
    checks.extend([window, observed_quantity(claim, evidence.get("supply_candidates", [])),
                   prior_claims(claim, evidence.get("related_claim_records", [])),
                   pts_valuation(claim, evidence.get("sku_records", []))])
    checks.append(check("required_evidence", "needs_review",
                        "Signed claim form, applicable physical/challan/LR verification and Finance authorization are not established by CSV status, verifier name or remarks. Short-supply document requirements need clarification.",
                        "§§5.3–5.6", [claim]))
    return checks


def assess_claim_screening(checks: list[RuleCheck]) -> ClaimAssessment | None:
    """Route completed record screens independently of unverified documents.

    A conflict is a potential rejection for reconciliation, never a final decision.
    Missing physical/documentary evidence cannot be verified from CSV status.
    """
    records = [c for c in checks if c.rule_id != "required_evidence"]
    if not records:
        return None
    conflicts = [c for c in records if c.outcome == "conflict"]
    reviews = [c for c in records if c.outcome == "needs_review"]
    route = "potential_rejection" if conflicts else "human_review" if reviews else "records_passed"
    actions = {
        "records_passed": "Record checks passed. Collect and verify the required documents before requesting Finance approval.",
        "potential_rejection": "Reconcile the flagged record conflicts and applicable policy exceptions before Finance considers rejection.",
        "human_review": "Resolve the missing or ambiguous record evidence, then rerun the screening.",
    }
    documents = [c.message for c in checks if c.rule_id == "required_evidence"]
    if not documents:
        documents = ["Obtain the applicable claim documents, physical verification and Finance authorization; these have not been verified by this screening."]
    # The missing-invoice alternative is an actionable document request as well
    # as a record-identity issue. It must not disappear behind the generic gap.
    documents = [c.message for c in reviews if c.rule_id == "invoice_identity"] + documents
    reasons = [c.message for c in [*conflicts, *reviews]] or ["All available record checks passed, subject to their stated data-coverage and policy assumptions."]
    return ClaimAssessment(record_screening=route,
        passed_checks=sum(c.outcome == "pass" for c in records), record_check_count=len(records),
        conflict_rule_ids=[c.rule_id for c in conflicts], review_rule_ids=[c.rule_id for c in reviews],
        reasons=reasons, document_requests=list(dict.fromkeys(documents)), next_action=actions[route])


def credit_review_opportunity(records):
    """Equal-quantity later-credit pool, never confirmed duplicate goods/recovery."""
    from collections import defaultdict
    groups, candidates, uncertain = defaultdict(list), [], []
    for row in records:
        v = row.values
        qty = number(v.get("qty_claimed"),whole=True)
        if not row.provisional_analysis_included or v.get("status")!="Credited" or not qty: continue
        key = tuple(v.get(k,"") for k in ("stockist_code","batch_no","sku_code"))+(str(qty),)
        if all(key): groups[key].append(row)
    for rows in groups.values():
        if len({r.values.get("claim_no") for r in rows})<2 or len({r.values.get("credit_note_no") for r in rows if r.values.get("credit_note_no")})<2: continue
        if any(not r.values.get("claim_no") or not r.values.get("credit_note_no") or not parsed_date(r.values.get("credit_note_date")) or not parsed_date(r.values.get("claim_date")) or number(r.values.get("credit_value_inr")) is None for r in rows):
            uncertain.extend(r.source_row for r in rows)
            continue
        ordered = sorted(rows,key=lambda r:(r.values["credit_note_date"],r.values["claim_date"],r.values["claim_no"],r.source_row))
        for later in ordered[1:]:
            if later.values["credit_note_no"]==ordered[0].values["credit_note_no"]: continue
            candidates.append({"earlier_record":ordered[0].model_dump(),"later_record":later.model_dump(),"review_amount_inr":later.values["credit_value_inr"]})
    return {"candidate_count":len(candidates),"known_review_amount_inr":str(sum((Decimal(c["review_amount_inr"]) for c in candidates),Decimal(0))),
        "candidates":candidates,"unresolved_source_rows":sorted(set(uncertain)),"confirmed_recovery_inr":None,
        "formula":"Sum later recorded credit values for same-stockist/batch/SKU/quantity groups with distinct claim and credit-note references; retain earliest credit provisionally.",
        "assumptions":["Historical review pool, not annual benefit. Equal quantity and matching IDs do not establish the same returned goods.",
            "Finance must check goods, original supply, legitimate partial returns, reversals and actual recoverability. No credit is automatically rejected or recovered.",
            "This can overlap expiry prevention and other claim flags. No combined savings total is calculated."]}


def scheme_efficiency_opportunity(trend, sales, skus):
    """FY26 free-goods sensitivity, before economic costs and lost contribution."""
    from collections import defaultdict
    masters = defaultdict(list)
    for r in skus:
        if r.provisional_analysis_included: masters[r.values.get("sku_code","")].append(r)
    selected = [q for q in trend["quarters"] if q["quarter"] in {"FY26Q1","FY26Q2","FY26Q3","FY26Q4"}]
    foc, foc_rows, unknown = Decimal(0), [], []
    for row in sales:
        v = row.values
        if not row.provisional_analysis_included or not ("2025-04-01"<=v.get("invoice_date","")<="2026-03-31") or not v.get("scheme_code","").startswith("QS-"): continue
        foc_rows.append(row.source_row)
        matching = masters[v.get("sku_code","")]
        pts = number(matching[0].values.get("pts_inr")) if len(matching)==1 else None
        qty = number(v.get("free_qty"),whole=True)
        if qty is None or pts is None or pts<=0: unknown.append(row.source_row)
        else: foc += qty*pts
    coverage = trend.get("data_snapshot",{}).get("date_ranges",{}).get("primary_sales.invoice_date",{})
    complete = len(selected)==4 and not any(q["unvalued_sales_rows"] for q in selected) and not trend["undated_source_rows"]["sales"] and not unknown and bool(coverage.get("min") and coverage.get("max")) and coverage["min"]<="2025-04-01" and coverage["max"]>="2026-03-31"
    paid = sum((Decimal(q["paid_primary_value_inr"]) for q in selected),Decimal(0)) if complete else None
    return {"state":"scenario_available" if complete and paid and paid>0 else "needs_evidence","period":"FY26 · Apr 2025–Mar 2026",
        "paid_primary_value_inr":str(paid) if paid is not None else None,"known_qs_foc_value_inr":str(foc),
        "foc_pct_of_paid":str(foc/paid*100) if complete and paid and paid>0 else None,
        "scenarios":[{"reduction_percentage_points":str(pp),"annual_pts_reduction_inr":str(paid*pp/100)} for pp in (Decimal('.25'),Decimal('.50'))] if complete and paid and paid>0 else [],
        "source_quarters":selected,"foc_source_rows":foc_rows,"unvalued_source_rows":unknown,"net_savings_inr":None,
        "formula":"FY26 paid primary value at case-master PTS × assumed reduction in free-goods spend percentage points / 100.",
        "assumptions":["Illustrative PTS-valued trade-spend reduction, not cash cost or incremental profit. FY26 sales base is held constant.",
            "Assumes no lost profitable sales. Confirm marginal goods cost, demand, competition and lost contribution before cutting a scheme.",
            "An above-cap scheme may have CFO approval. Spend above 3% is not proof of unauthorized expenditure.",
            "Expiry avoided through scheme changes stays in the shared expiry-prevention envelope, not an added benefit here."]}


def expiry_prevention_opportunity(trend):
    """Sensitivity on the agreed Apr–Sep 2026 baseline, not a savings forecast."""
    selected = [q for q in trend["quarters"] if q["quarter"] in {"FY27Q1","FY27Q2"}]
    coverage = trend.get("data_snapshot",{}).get("date_ranges",{}).get("expiry_claims.claim_date",{})
    complete = (len(selected)==2 and not trend["undated_source_rows"]["claims"]
        and all(not q["unvalued_claim_rows"] for q in selected)
        and bool(coverage.get("min") and coverage.get("max"))
        and coverage["min"] <= "2026-04-01" and coverage["max"] >= "2026-09-30")
    baseline = sum((Decimal(q["claim_value_inr"]) for q in selected),Decimal(0)) if complete else None
    annual = baseline*2 if baseline is not None else None
    return {"state":"scenario_available" if complete else "needs_evidence",
        "baseline_start":"2026-04-01","baseline_end":"2026-09-30",
        "baseline_value_inr":str(baseline) if baseline is not None else None,
        "annualisation_factor":"2","annualised_exposure_inr":str(annual) if annual is not None else None,
        "scenarios":[{"reduction_pct":pct,"annual_gross_reduction_inr":str(annual*Decimal(pct)/100)} for pct in range(10,21)] if annual is not None else [],
        "confirmed_savings_inr":None,"net_benefit_inr":None,
        "formula":"Apr–Sep 2026 logged NE/expired claim value at case-master PTS × 2 × assumed prevention percentage / 100.",
        "source_quarters":selected,"data_snapshot":trend.get("data_snapshot",{}),
        "assumptions":["The selected percentage is an unvalidated prevention assumption, not a measured model result.",
            "Doubling six months assumes a representative year; this is not seasonally adjusted or a forecast.",
            "Baseline includes logged claims across recorded statuses at case-master PTS, not confirmed physical waste, payable credits or cash costs.",
            "Gross PTS-valued exposure reduction is not net profit. Validate avoided credits/write-offs, intervention costs and lost contribution before reporting savings.",
            "Use one shared expiry-prevention benefit envelope across allocation, FEFO and schemes. Do not add overlapping benefits.",
            "Actual benefit needs a baseline/comparison period, intervention evidence, Finance validation and costs. Confirmed savings are not established."]}


def claim_value_summary(records, skus):
    """Known subtotal at the audit's master-PTS basis; never a payable/recovery sum."""
    total, entries, unvalued = Decimal(0), [], []
    for row in records:
        valuation = pts_valuation(row,skus)
        value = valuation.calculations.get("reconstructed_claim_value_inr")
        if value is None: unvalued.append(row.source_row)
        else:
            total += Decimal(value)
            entries.append({"source_file":row.source_file,"source_row":row.source_row,
                "claim_no":row.values.get("claim_no",""),"qty_claimed":row.values.get("qty_claimed",""),
                "calculations":valuation.calculations,"sources":[r.model_dump() for r in valuation.sources]})
    return {"known_value_inr":str(total) if entries or not records else None,
            "valued_entries":len(entries),"unvalued_source_rows":unvalued,"entries":entries,
            "basis":"Claim-audit master PTS × claimed whole packs. Known subtotal only; not approved liability, confirmed loss or recoverable savings."}


def quarterly_return_rates(claims, sales, skus):
    """Logged NE/expired value / paid primary value, both at case-master PTS.

    Claim reconstruction reuses the audit valuation rule. No status filter implies
    settlement, and unknown quantities/prices never become a zero-valued claim.
    """
    from collections import defaultdict
    masters = defaultdict(list)
    for row in skus:
        if row.provisional_analysis_included: masters[row.values.get("sku_code","")].append(row)
    buckets = {}
    undated = {"claims":[],"sales":[]}
    def bucket(raw_date,kind,row):
        parsed = parsed_date(raw_date)
        if parsed is None:
            undated[kind].append(row.source_row)
            return None
        quarter = (parsed.month-4)%12//3+1
        fiscal = parsed.year+1 if parsed.month>=4 else parsed.year
        key = f"FY{fiscal%100:02}Q{quarter}"
        if key not in buckets:
            month = ((quarter-1)*3+3)%12+1
            year = fiscal-1 if quarter<4 else fiscal
            buckets[key] = {"quarter":key,"start_date":date(year,month,1).isoformat(),
                "claim_value_inr":Decimal(0),"paid_primary_value_inr":Decimal(0),
                "claim_source_rows":[],"sales_source_rows":[],"unvalued_claim_rows":[],"unvalued_sales_rows":[]}
        return buckets[key]
    for row in sales:
        if not row.provisional_analysis_included: continue
        group = bucket(row.values.get("invoice_date"),"sales",row)
        if group is None: continue
        group["sales_source_rows"].append(row.source_row)
        matching = masters[row.values.get("sku_code","")]
        qty = number(row.values.get("invoiced_qty"),whole=True)
        pts = number(matching[0].values.get("pts_inr")) if len(matching)==1 else None
        if qty is None or pts is None or pts<=0: group["unvalued_sales_rows"].append(row.source_row)
        else: group["paid_primary_value_inr"] += qty*pts
    for row in claims:
        if not row.provisional_analysis_included or row.values.get("claim_type","").strip().casefold() not in {"near expiry","expired"}: continue
        group = bucket(row.values.get("claim_date"),"claims",row)
        if group is None: continue
        group["claim_source_rows"].append(row.source_row)
        valuation = pts_valuation(row,masters[row.values.get("sku_code","")])
        value = valuation.calculations.get("reconstructed_claim_value_inr")
        if value is None: group["unvalued_claim_rows"].append(row.source_row)
        else: group["claim_value_inr"] += Decimal(value)
    quarters = []
    for group in sorted(buckets.values(),key=lambda g:g["start_date"]):
        reliable = not group["unvalued_claim_rows"] and not group["unvalued_sales_rows"] and group["paid_primary_value_inr"]>0 and not any(undated.values())
        rate = group["claim_value_inr"]/group["paid_primary_value_inr"]*100 if reliable else None
        quarters.append({**group,"claim_value_inr":str(group["claim_value_inr"]),"paid_primary_value_inr":str(group["paid_primary_value_inr"]),
            "rate_pct":str(rate) if rate is not None else None})
    return {"quarters":quarters,"undated_source_rows":undated,
        "formula":"100 × logged near-expiry/expired claimed packs × case-master PTS / paid invoiced packs × case-master PTS, grouped by respective claim/invoice financial quarter.",
        "assumptions":["Includes logged near-expiry and expired claim entries across recorded statuses. This is not a paid-return, net-sales or loss rate.",
            "Reuses claim-audit PTS reconstruction and provisionally included CSV rows. Both numerator and denominator use case-master PTS; historical prices are unavailable.",
            "Free packs are excluded from paid primary sales. Missing valuation or undated relevant rows make the rate unknown, not zero.",
            "Claim and invoice quarters are separate cohorts, not linked sales-to-eventual-return cohorts. Quarters describe available extract coverage."]}


def overview_reporting_periods(trend):
    """Aggregate existing quarter valuations with Decimal, retaining date coverage.

    No annualisation and no averaging percentages. Unknown valuation/date evidence
    remains unknown instead of silently creating a complete-looking total.
    """
    from calendar import monthrange
    quarters = trend['quarters']
    if not quarters: return []
    ranges = trend.get('data_snapshot', {}).get('date_ranges', {})
    relevant = [ranges.get(key, {}) for key in ('primary_sales.invoice_date','expiry_claims.claim_date')]
    starts = [parsed_date(r.get('min')) for r in relevant if parsed_date(r.get('min'))]
    ends = [parsed_date(r.get('max')) for r in relevant if parsed_date(r.get('max'))]
    def quarter_end(q):
        start = date.fromisoformat(q['start_date'])
        end_month = start.month + 2
        return date(start.year, end_month, monthrange(start.year, end_month)[1])
    available_start = min(starts) if starts else date.fromisoformat(quarters[0]['start_date'])
    available_end = max(ends) if ends else quarter_end(quarters[-1])
    periods = []
    def add(kind, code, label, selected, nominal_start, nominal_end):
        start, end = max(nominal_start, available_start), min(nominal_end, available_end)
        partial = kind != 'all' and (start > nominal_start or end < nominal_end or kind == 'year' and len(selected) < 4)
        invalid_sales = sum(len(q['unvalued_sales_rows']) for q in selected)
        invalid_claims = sum(len(q['unvalued_claim_rows']) for q in selected)
        undated = trend['undated_source_rows']
        sales = None if invalid_sales or undated['sales'] else sum((Decimal(q['paid_primary_value_inr']) for q in selected), Decimal(0))
        claims = None if invalid_claims or undated['claims'] else sum((Decimal(q['claim_value_inr']) for q in selected), Decimal(0))
        rate = claims / sales * 100 if claims is not None and sales is not None and sales > 0 else None
        periods.append({'id':code,'kind':kind,'label':label + (' · partial year' if partial and kind == 'year' else ' · partial quarter' if partial else ''),
            'start_date':start.isoformat(),'end_date':end.isoformat(),'is_partial':partial,
            'quarter_codes':[q['quarter'] for q in selected],
            'paid_primary_value_inr':str(sales) if sales is not None else None,
            'claim_value_inr':str(claims) if claims is not None else None,
            'rate_pct':str(rate) if rate is not None else None,
            'unvalued_sales_count':invalid_sales,'unvalued_claim_count':invalid_claims,
            'undated_sales_count':len(undated['sales']),'undated_claim_count':len(undated['claims'])})
    for q in quarters:
        add('quarter',q['quarter'],q['quarter'],[q],date.fromisoformat(q['start_date']),quarter_end(q))
    years = {}
    for q in quarters: years.setdefault(q['quarter'].split('Q')[0], []).append(q)
    for fiscal, selected in years.items():
        first = date.fromisoformat(selected[0]['start_date'])
        start_year = first.year if first.month >= 4 else first.year - 1
        add('year',fiscal,fiscal,selected,date(start_year,4,1),date(start_year+1,3,31))
    add('all','all','All available data',quarters,available_start,available_end)
    return periods


def review_scheme_order(bundle, form):
    """Screen registered terms; ambiguous mechanics never become approval."""
    from datetime import timedelta
    from agent.scheme_register import registered_schemes, POLICY_SOURCE
    evidence = bundle["evidence"]
    registered = next((s for s in registered_schemes() if s["scheme_code"] == form.scheme_code),None)
    submitted = SubmittedClaim(values={k:str(v) for k,v in form.model_dump(mode="json",exclude_none=True).items()})
    checks = []
    def add(key, outcome, message, clause, rows=(), calculations=None, assumptions=()):
        checks.append(check(key,outcome,message,clause,[submitted,*rows],calculations,assumptions))
    add("scheme_code","pass" if registered else "needs_review",
        f"Registered circular {registered['circular']} found." if registered else "Code is absent from the supplied register. Obtain the circular; do not extrapolate a scheme.","Annexure B, pp5–6")
    stockists = [r for r in evidence["stockist_records"] if r.provisional_analysis_included]
    skus = [r for r in evidence["sku_records"] if r.provisional_analysis_included]
    add("stockist_identity","pass" if len(stockists)==1 else "needs_review",
        "One stockist master found; this does not authenticate the requester or establish licence/credit clearance." if len(stockists)==1 else "Stockist master is missing or ambiguous.","§8.3",evidence["stockist_records"])
    sku_ok = bool(registered and form.sku_code in registered["eligible_skus"])
    add("eligible_sku","pass" if sku_ok and len(skus)==1 else "conflict" if registered and not sku_ok else "needs_review",
        "SKU is listed for this registered tier." if sku_ok and len(skus)==1 else "SKU is not eligible for this registered scheme." if registered and not sku_ok else "SKU identity or scheme terms need verification.","Annexure B, pp5–6",evidence["sku_records"])
    date_ok = bool(registered and registered["valid_from"] <= form.invoice_date.isoformat() <= registered["valid_to"])
    add("validity_window","pass" if date_ok else "conflict" if registered else "needs_review",
        f"Invoice date is {'inside' if date_ok else 'outside'} {registered['valid_from']} through {registered['valid_to']}, inclusive." if registered else "Validity cannot be determined without the circular.","Annexure B, pp5–6")
    start, end = date.fromisoformat(bundle["history_start"]), date.fromisoformat(bundle["history_end_exclusive"])
    months, issues = [], []
    cursor = start
    for _ in range(3):
        key = cursor.strftime("%Y-%m")
        raw = [r for r in evidence["purchase_records"] if r.values.get("invoice_date","").startswith(key+"-")]
        included = [r for r in raw if r.provisional_analysis_included]
        quantities = [(number(r.values.get("invoiced_qty"),whole=True),number(r.values.get("free_qty"),whole=True)) for r in included]
        valid = bool(included) and all(p is not None and f is not None for p,f in quantities)
        if not included: issues.append(f"No observed purchase rows in {key}; zero purchases are not confirmed.")
        if included and not valid: issues.append(f"Invalid purchase quantity in {key}.")
        if len(raw)!=len(included): issues.append(f"Flagged repeat exclusions in {key} need confirmation.")
        paid = sum((p for p,f in quantities),Decimal(0)) if valid else None
        total = sum((p+f for p,f in quantities),Decimal(0)) if valid else None
        months.append({"month":key,"paid_packs_observed":str(paid) if paid is not None else None,
            "paid_plus_free_observed":str(total) if total is not None else None,
            "included_rows":len(included),"raw_rows":len(raw),"source_rows":[r.source_row for r in raw]})
        cursor = date(cursor.year+1,1,1) if cursor.month==12 else date(cursor.year,cursor.month+1,1)
    coverage = bundle["data_snapshot"].get("date_ranges",{}).get("primary_sales.invoice_date",{})
    if not coverage.get("min") or not coverage.get("max") or coverage["min"]>start.isoformat() or coverage["max"]<(end-timedelta(days=1)).isoformat():
        issues.append("The extract does not span the complete comparison period.")
    if evidence.get("invalid_date_records"): issues.append("Matching stockist/SKU rows have invalid dates; history is unresolved.")
    valid_totals = all(m["paid_packs_observed"] is not None for m in months)
    # 1.5 × (three-month sum / 3) = sum / 2. Do not round the average first.
    minimum_paid = sum((Decimal(m["paid_packs_observed"]) for m in months),Decimal(0))/2 if valid_totals else None
    minimum_total = sum((Decimal(m["paid_plus_free_observed"]) for m in months),Decimal(0))/2 if valid_totals else None
    minimum_outcome = "needs_review"
    if registered and not issues and minimum_paid is not None:
        minimum_outcome = "conflict" if form.paid_packs < minimum_paid else "pass" if form.paid_packs >= minimum_total else "needs_review"
    assumptions = ["Previous three months provisionally means three complete calendar months before the invoice month.",
        "Compare the proposed paid order with paid-only and paid-plus-free histories across all billing C&Fs. Confirm this basis and ledger completeness with Sales Ops.",
        "Use invoiced_qty, not ordered_qty. Repeat exclusions remain provisional."]
    add("minimum_purchase",minimum_outcome,
        {"pass":"Paid quantity meets both observed purchase bases, conditional on the history assumptions.","conflict":"Paid quantity is below the minimum under both observed purchase bases.","needs_review":"Resolve history gaps or the paid-versus-total purchase basis before establishing the minimum."}[minimum_outcome],"Annexure B, pp5–6",[*evidence["purchase_records"],*evidence.get("invalid_date_records",[])],
        {"history_start":start.isoformat(),"history_end_exclusive":end.isoformat(),"proposed_paid_packs":str(form.paid_packs),
         "minimum_paid_basis":str(minimum_paid) if minimum_paid is not None else "Unknown",
         "minimum_paid_plus_free_basis":str(minimum_total) if minimum_total is not None else "Unknown"},[*assumptions,*issues])
    exact = Decimal(form.paid_packs)*registered["free_ratio"]/registered["paid_ratio"] if registered else None
    settled = bool(registered and form.paid_packs % registered["paid_ratio"] == 0)
    allowed = bool(registered and sku_ok and date_ok and len(skus)==1 and len(stockists)==1 and minimum_outcome!="conflict")
    conditional_free = int(exact) if allowed and settled else None
    if not allowed:
        outcome,message="needs_review","No entitlement established: resolve code, SKU, date, identity or minimum-order conflicts."
    elif not settled:
        outcome,message="needs_review",f"Ratio result is {exact} free packs, but the paid order is not a multiple of ten. Confirm complete-block versus proportional treatment and rounding. No entitlement assigned."
    elif form.proposed_free_packs is not None and form.proposed_free_packs != conditional_free:
        outcome,message="conflict",f"Proposed free quantity {form.proposed_free_packs} differs from the conditional ratio result {conditional_free}."
    else:
        outcome,message="pass",f"Conditional ratio result: {conditional_free} free packs. History, stock norms and approvals remain separate checks."
    add("free_quantity",outcome,message,"Annexure B, pp5–6",calculations={"ratio":f"{registered['paid_ratio']} + {registered['free_ratio']}" if registered else "Unknown",
        "unrounded_ratio_result":str(exact) if exact is not None else "Unknown","conditional_free_packs":str(conditional_free) if conditional_free is not None else "Not established"},assumptions=["No undocumented rounding or invoice-splitting rule is applied. This is not approved entitlement."])
    add("stock_norm","needs_review","Obtain SKU-specific stockist closing stock, average secondary sales and RSM confirmation. Primary purchases and C&F stock do not establish the 2.5-month stockist norm.","§4.5")
    add("approvals_and_cap","needs_review","Confirm Sales proposal, Commercial Finance accrual check and NSM approval. The 3% cap is portfolio-wide for the quarter; above-cap schemes also need CFO approval. This single-order review does not establish cap compliance or approval.","§§4.3–4.4")
    return {"status":"scheme_review_ready","checks":checks,"evidence":evidence,"data_snapshot":bundle["data_snapshot"],
        "warnings":[*assumptions,*issues,"Read-only proposal review; no order, free goods or credit is issued."],
        "scheme_review":{"submitted_order":form.model_dump(mode="json"),"registered_terms":registered,"policy_source":POLICY_SOURCE,
            "months":months,"history_issues":issues,"conditional_free_packs":conditional_free,
            "unrounded_ratio_result":str(exact) if exact is not None else None,
            "assessment":"potential_conflict" if any(c.outcome=="conflict" for c in checks) else "needs_information"}}


def review_stock_snapshot(bundle: dict, options) -> dict:
    """Read-only stock screen and explicitly provisional CDC allocation scenario.

    Outward is used ONCE per location/SKU, never once per batch. It is a proxy,
    not allocated forecast volume. Repeated batch-grain quantities are withheld.
    """
    from collections import defaultdict
    from datetime import timedelta
    from decimal import ROUND_FLOOR

    selected = bundle["snapshot_date"]
    as_of = parsed_date(selected)
    assumptions = [
        "Static same-date snapshots; missing coverage is not zero stock.",
        "Cover and proposed quantities use the rolling-three-month outward measure once per location/SKU. Its SKU grain is provisional; it is not allocated forecast volume or confirmed demand.",
        "Two-month retained cover and a 1.2-month recipient cap are scenario analogues of allocated-volume planning limits, not proof of policy compliance. Actual forecast allocations are required.",
        "Route via CDC only. Regional Distribution Manager requests the return; Head of Supply Chain approval is required. No direct inter-C&F movement.",
        "Typical return-to-CDC lead time is 10–14 days. Screening uses 14 days; onward transit time is unknown. Recheck 60-day block and 60% residual shelf life on the actual outbound date.",
        "WMS holds, physical availability, actual demand, freight/handling costs and approvals must be confirmed. Suggestions do not execute transfers or establish savings.",
    ]
    output = {"snapshot_date":selected,"available_dates":bundle["available_dates"],
              "assumptions":assumptions,"policy_reference":"SC-AGR-CF-003 Schedule 2.1–2.5, p3; CO-POL-014 §6 (60% residual shelf life and 60-day block)",
              "parameters":{"excess_cover_months":str(options.excess_cover_months),"retained_cover_months":"2","recipient_cap_months":"1.2","near_expiry_days":options.near_expiry_days,"cdc_planning_lead_days":14},
              "summary":{},"groups":[],"locations":[],"near_expiry":[],"suggestions":[]}
    if not as_of or selected not in bundle["available_dates"]:
        return {"status":"stock_snapshot_not_found","stock_review":output,"evidence":bundle["evidence"],"data_snapshot":bundle["data_snapshot"],"warnings":assumptions}
    evidence = bundle["evidence"]
    skus, batches, grouped = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in evidence["sku_records"]:
        if row.provisional_analysis_included: skus[row.values["sku_code"]].append(row)
    for row in evidence["batch_records"]:
        if row.provisional_analysis_included: batches[row.values["batch_no"]].append(row)
    for row in evidence["inventory_records"]:
        if row.provisional_analysis_included: grouped[(row.values["cnf_code"],row.values["sku_code"])].append(row)
    expected = {(cnf,sku) for cnf in bundle["locations"] for sku in skus}
    eligible = defaultdict(list)
    planning_date = as_of + timedelta(days=14)
    for cnf,sku in sorted(expected | set(grouped)):
        rows = grouped.get((cnf,sku), [])
        sku_row = skus[sku][0] if len(skus[sku]) == 1 else None
        quantities = [number(r.values.get("qty_on_hand_packs"),whole=True) for r in rows]
        outward_values = [number(r.values.get("avg_monthly_outward_packs")) for r in rows]
        batches_seen = [r.values.get("batch_no", "") for r in rows]
        reasons = []
        if not rows: reasons.append("Snapshot coverage missing; do not treat as zero.")
        if len(set(batches_seen)) != len(batches_seen): reasons.append("Repeated location/SKU/batch rows: resolve omitted grain or export issue before summing quantities.")
        if rows and any(value is None for value in quantities): reasons.append("Invalid or missing stock quantity.")
        if any(not batch for batch in batches_seen) and any(batches_seen): reasons.append("Zero-stock marker mixed with batch rows.")
        if not sku_row: reasons.append("SKU master missing or ambiguous.")
        if len(bundle["locations"].get(cnf, [])) != 1: reasons.append("Location city mapping is ambiguous.")
        quantity_usable = bool(rows) and not reasons
        total = sum(quantities,Decimal(0)) if quantity_usable else None
        outward = outward_values[0] if rows and all(value is not None for value in outward_values) and len(set(outward_values)) == 1 else None
        if rows and outward is None: reasons.append("Outward measure differs across batch rows or is missing; cover is unavailable.")
        cover = total/outward if total is not None and outward is not None and outward > 0 else None
        excess = cover is not None and cover > options.excess_cover_months
        group = {"cnf_code":cnf,"city":next(iter(bundle["locations"].get(cnf, [])),"Unknown"),"sku_code":sku,
                 "product":sku_row.values.get("product_description",sku) if sku_row else sku,
                 "source_rows":[r.source_row for r in rows],"quantity_usable":quantity_usable,"quantity_packs":str(total) if total is not None else None,
                 "outward_once_packs":str(outward) if outward is not None else None,"cover_months":str(cover.quantize(Decimal('.01'))) if cover is not None else None,
                 "stockout":total == 0 if total is not None else False,"excess":excess,"near_expiry":False,
                 "scenario_excess_packs":str(max(Decimal(0),total-2*outward)) if excess else None,
                 "status":"missing" if not rows else "needs_review" if not quantity_usable else "stockout" if total == 0 else "excess_proxy" if excess else "observed_stock",
                 "issues":reasons}
        for row in rows:
            qty = number(row.values.get("qty_on_hand_packs"),whole=True)
            if qty is None or qty <= 0: continue
            batch_no = row.values.get("batch_no", "")
            master = batches[batch_no][0] if len(batches[batch_no]) == 1 else None
            expiry = parsed_date(row.values.get("expiry_date"))
            master_expiry = parsed_date(master.values.get("expiry_date")) if master else None
            mfg = parsed_date(master.values.get("mfg_date")) if master else None
            identity_ok = bool(master and sku_row and master.values.get("sku_code") == sku and expiry and expiry == master_expiry and mfg and mfg < expiry and mfg <= as_of)
            days = (expiry-as_of).days if expiry else None
            if not identity_ok:
                group["issues"].append(f"Batch {batch_no or '(blank)'} identity/expiry needs verification; excluded from transfer quantities.")
            if days is not None and days <= options.near_expiry_days:
                group["near_expiry"] = True
                pts = number(sku_row.values.get("pts_inr")) if sku_row else None
                # A repeated sibling batch blocks the SKU total, not an otherwise
                # unique batch's exposure. Transfers still require a usable group.
                batch_repeated = batches_seen.count(batch_no) > 1
                row_quantity_usable = bool(batch_no and not batch_repeated and sku_row and len(bundle["locations"].get(cnf, [])) == 1)
                row_note = ("Repeated rows for this location/SKU/batch; clarify before summing or valuing."
                            if batch_repeated else "Unique batch row; quantity can be assessed independently.")
                if not row_quantity_usable and not batch_repeated:
                    row_note = "Batch, SKU or location identity needs clarification before valuation."
                if not identity_ok:
                    row_note += " Batch identity, manufacturing date or expiry does not pass the master checks."
                if pts is None:
                    row_note += " Master PTS is unavailable."
                value = qty*pts if row_quantity_usable and identity_ok and pts is not None else None
                output["near_expiry"].append({"cnf_code":cnf,"city":group["city"],"sku_code":sku,"batch_no":batch_no,
                    "expiry_date":expiry.isoformat(),"days_to_expiry":days,"packs_observed":str(qty),"quantity_usable":row_quantity_usable,
                    "group_quantity_usable":quantity_usable,"batch_repeated":batch_repeated,
                    "related_batch_source_rows":[r.source_row for r in rows if r.values.get("batch_no", "") == batch_no],
                    "master_pts_exposure_inr":str(value) if value is not None else None,
                    "screen":"expired" if days < 0 else "under_60_days" if days < 60 else "near_expiry",
                    "inventory_source_row":row.source_row,"batch_source_row":master.source_row if master else None,
                    "sku_source_row":sku_row.source_row if sku_row else None,
                    "note":row_note})
            if quantity_usable and identity_ok:
                remaining = (expiry-planning_date).days
                lifetime = (expiry-mfg).days
                if remaining >= 60 and remaining*5 >= lifetime*3:
                    eligible[(cnf,sku)].append({"batch_no":batch_no,"expiry_date":expiry.isoformat(),"remaining_days_at_cdc_plan":remaining,
                        "remaining_shelf_life_pct":str((Decimal(remaining)*100/Decimal(lifetime)).quantize(Decimal('.1'))),
                        "packs":qty,"inventory_source_row":row.source_row,"batch_source_row":master.source_row,"sku_source_row":sku_row.source_row})
        output["groups"].append(group)
    groups = output["groups"]
    budgets, batch_remaining, recipient_need, shipment_remaining = {}, {}, {}, {}
    for group in groups:
        key = (group["cnf_code"],group["sku_code"])
        out = number(group["outward_once_packs"])
        qty = number(group["quantity_packs"])
        if out is None or out <= 0 or qty is None: continue
        if group["excess"]:
            available = sum((batch["packs"] for batch in eligible[key]),Decimal(0))
            budgets[key] = max(Decimal(0),min(qty-2*out,available-2*out))
            for batch in eligible[key]: batch_remaining[(*key,batch["batch_no"])] = batch["packs"]
        if qty < 2*out:
            recipient_need[key] = 2*out-qty
            shipment_remaining[key] = (Decimal('1.2')*out).to_integral_value(rounding=ROUND_FLOOR)
    receivers = sorted([g for g in groups if (g["cnf_code"],g["sku_code"]) in recipient_need],key=lambda g:(not g["stockout"],Decimal(g["cover_months"] or '0'),g["cnf_code"],g["sku_code"]))
    for recipient in receivers:
        receiver_key = (recipient["cnf_code"],recipient["sku_code"])
        donors = [g for g in groups if g["sku_code"] == recipient["sku_code"] and g["cnf_code"] != recipient["cnf_code"] and budgets.get((g["cnf_code"],g["sku_code"]),0) > 0]
        donors.sort(key=lambda g:(-Decimal(g["cover_months"]),g["cnf_code"]))
        for donor in donors:
            donor_key = (donor["cnf_code"],donor["sku_code"])
            for batch in sorted(eligible[donor_key],key=lambda b:(b["expiry_date"],b["batch_no"])):
                batch_key = (*donor_key,batch["batch_no"])
                proposed = min(budgets[donor_key],batch_remaining[batch_key],recipient_need[receiver_key],shipment_remaining[receiver_key]).to_integral_value(rounding=ROUND_FLOOR)
                if proposed <= 0: continue
                budgets[donor_key] -= proposed
                batch_remaining[batch_key] -= proposed
                recipient_need[receiver_key] -= proposed
                shipment_remaining[receiver_key] -= proposed
                output["suggestions"].append({"from_cnf":donor["cnf_code"],"from_city":donor["city"],"to_cnf":recipient["cnf_code"],"to_city":recipient["city"],
                    "via":"CDC","sku_code":recipient["sku_code"],"product":recipient["product"],"batch_no":batch["batch_no"],"expiry_date":batch["expiry_date"],
                    "scenario_packs":str(proposed),"remaining_days_at_cdc_plan":batch["remaining_days_at_cdc_plan"],"remaining_shelf_life_pct":batch["remaining_shelf_life_pct"],
                    "donor_source_rows":donor["source_rows"],"recipient_source_rows":recipient["source_rows"],"batch_source_row":batch["batch_source_row"],
                    "calculation":{"donor_stock_packs":donor["quantity_packs"],"donor_outward_once":donor["outward_once_packs"],
                        "eligible_donor_packs":str(sum((b["packs"] for b in eligible[donor_key]),Decimal(0))),"retained_months":"2",
                        "recipient_stock_packs":recipient["quantity_packs"],"recipient_outward_once":recipient["outward_once_packs"],"recipient_cap_months":"1.2"},
                    "status":"Human review required; no stock movement authorized"})
    exposures = output["near_expiry"]
    values = [Decimal(row["master_pts_exposure_inr"]) for row in exposures if row["master_pts_exposure_inr"] is not None]
    output["summary"] = {"observed_groups":sum(g["status"] != "missing" for g in groups),"missing_groups":sum(g["status"] == "missing" for g in groups),
        "stockout_groups":sum(g["stockout"] for g in groups),"excess_groups":sum(g["excess"] for g in groups),
        "uncertain_quantity_groups":sum(g["status"] == "needs_review" for g in groups),"near_expiry_groups":sum(g["near_expiry"] for g in groups),
        "near_expiry_known_value_inr":str(sum(values,Decimal(0))) if values or not exposures else None,
        "near_expiry_unvalued_rows":sum(row["master_pts_exposure_inr"] is None for row in exposures),"suggestion_count":len(output["suggestions"])}
    for cnf,cities in sorted(bundle["locations"].items()):
        local = [g for g in groups if g["cnf_code"] == cnf]
        output["locations"].append({"cnf_code":cnf,"city":cities[0] if len(cities)==1 else "Ambiguous city",
            "observed_skus":sum(g["status"] != "missing" for g in local),"missing_skus":sum(g["status"] == "missing" for g in local),
            "stockout_skus":sum(g["stockout"] for g in local),"excess_skus":sum(g["excess"] for g in local),"uncertain_skus":sum(g["status"] == "needs_review" for g in local)})
    return {"status":"stock_review_ready","stock_review":output,"evidence":evidence,"data_snapshot":bundle["data_snapshot"],"warnings":assumptions}
