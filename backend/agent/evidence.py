"""Read-only indexes over the reversible discovery copies, with source provenance.

No discovery report is rerun inside a request. Deployments must package discovery/
cleaned alongside backend, or set SANKALP_DATA_DIR to that same validated bundle.
"""
import csv
import hashlib
import io
import json
import os
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from agent.schemas import ClaimForm, ClaimSearch, SourceRecord, SubmittedClaim

TABLE_KEYS = {
    "sku_master": "sku_code", "batch_master": "batch_no",
    "stockist_master": "stockist_code", "primary_sales": "invoice_no",
    "expiry_claims": "claim_no",
}
META = {"source_file", "source_row", "provisional_analysis_included",
        "exact_duplicate_of_source_row", "normalized_duplicate_of_source_row"}


def identifier(value: str) -> str:
    """Only trim/case input. Never guess punctuation, stockist identity or O/0."""
    return value.strip().upper()


class EvidenceUnavailable(Exception):
    """The packaged normalized dataset is missing or fails its manifest check."""


class EvidenceStore:
    def __init__(self, directory: Path):
        self._directory = directory
        self._stock_cache = None
        self._fefo_cache = None
        self._tables = {}
        self._indexes = {}
        self._supply = defaultdict(list)
        self._history = defaultdict(list)
        self._purchases_by_stockist_month = defaultdict(list)
        self._batch_history = {"primary_sales": defaultdict(list), "expiry_claims": defaultdict(list)}
        try:
            manifest_bytes = (directory / "manifest.json").read_bytes()
            manifest = json.loads(manifest_bytes)
            self._manifest = manifest
            hashes = {}
            for table, key in TABLE_KEYS.items():
                raw = (directory / f"{table}.csv").read_bytes()
                digest = hashlib.sha256(raw).hexdigest()
                if digest != manifest["files"][table]["cleaned_sha256"]:
                    raise ValueError("CSV does not match manifest")
                hashes[f"{table}.csv"] = digest
                records = []
                index = defaultdict(list)
                for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
                    if row["source_file"] != f"{table}.csv":
                        raise ValueError("Invalid source provenance")
                    record = SourceRecord(
                        source_file=row["source_file"], source_row=int(row["source_row"]),
                        values={k: v for k, v in row.items() if k not in META},
                        provisional_analysis_included=row["provisional_analysis_included"] == "true",
                        exact_duplicate_of_source_row=int(row["exact_duplicate_of_source_row"]) if row["exact_duplicate_of_source_row"] else None,
                        normalized_duplicate_of_source_row=int(row["normalized_duplicate_of_source_row"]) if row["normalized_duplicate_of_source_row"] else None,
                    )
                    records.append(record)
                    if table in self._batch_history:
                        self._batch_history[table][identifier(record.values.get("batch_no", ""))].append(record)
                    index[identifier(record.values[key])].append(record)
                    if table == "primary_sales":
                        self._supply[self._identity(record)].append(record)
                        self._purchases_by_stockist_month[(record.values.get('stockist_code', ''), record.values.get('invoice_date', '')[:7])].append(record)
                    elif table == "expiry_claims":
                        self._history[self._history_identity(record)].append(record)
                self._tables[table] = records
                self._indexes[table] = index
            self._snapshot = {
                "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                "cleaned_sha256": hashes,
                "date_ranges": {
                    f"{table}.{field}": self._date_range(table, field) for table, field in (
                        ("primary_sales", "invoice_date"), ("expiry_claims", "claim_date"),
                        ("expiry_claims", "credit_note_date"),
                    )
                },
                "basis": manifest["analysis_basis"],
            }
        except (OSError, ValueError, KeyError, TypeError, csv.Error) as err:
            raise EvidenceUnavailable("Evidence bundle is missing or invalid; rebuild or package the validated cleaned copies.") from err

    @staticmethod
    def _identity(record: SourceRecord) -> tuple:
        return tuple(record.values.get(k, "") for k in ("stockist_code", "cnf_code", "sku_code", "batch_no"))

    @staticmethod
    def _history_identity(record: SourceRecord) -> tuple:
        return tuple(record.values.get(k, "") for k in ("stockist_code", "batch_no"))

    def _date_range(self, table: str, field: str) -> dict:
        dates = [r.values[field] for r in self._tables[table] if r.values.get(field)]
        return {"field": field, "min": min(dates, default=None), "max": max(dates, default=None)}

    def _claim_links(self, values: dict[str, str], *, exclude_claim_no: str | None = None) -> dict:
        evidence = {}
        for label, table, field in (
            ("batch_records", "batch_master", "batch_no"),
            ("sku_records", "sku_master", "sku_code"),
            ("stockist_records", "stockist_master", "stockist_code"),
            ("invoice_records", "primary_sales", "original_invoice_ref"),
        ):
            evidence[label] = self._indexes[table].get(values.get(field, ""), []) if values.get(field) else []
        identity = tuple(values.get(k, "") for k in ("stockist_code", "cnf_code", "sku_code", "batch_no"))
        evidence["supply_candidates"] = self._supply.get(identity, []) if all(identity) else []
        history_identity = tuple(values.get(k, "") for k in ("stockist_code", "batch_no"))
        evidence["related_claim_records"] = [
            r for r in self._history.get(history_identity, []) if r.values["claim_no"] != exclude_claim_no
        ] if all(history_identity) else []
        return evidence

    def scheme_evidence(self, form) -> dict:
        """Same stockist/SKU purchases, across billing C&Fs, for three prior full months.

        Coverage describes observed extract dates, not a complete stockist ledger.
        Exact repeats retain their original source rows and exclusion flags.
        """
        from datetime import date
        month_index = form.invoice_date.year * 12 + form.invoice_date.month - 1
        start_index = month_index - 3
        start = date(start_index // 12, start_index % 12 + 1, 1)
        end = form.invoice_date.replace(day=1)
        rows = [r for r in self._tables["primary_sales"]
                if r.values.get("stockist_code") == form.stockist_code
                and r.values.get("sku_code") == form.sku_code
                and start.isoformat() <= r.values.get("invoice_date", "") < end.isoformat()]
        # Invalid dated identity rows cannot silently disappear from history quality checks.
        invalid = []
        for row in self._tables["primary_sales"]:
            if row.values.get("stockist_code") != form.stockist_code or row.values.get("sku_code") != form.sku_code:
                continue
            try: date.fromisoformat(row.values.get("invoice_date", ""))
            except ValueError: invalid.append(row)
        return {"history_start":start.isoformat(),"history_end_exclusive":end.isoformat(),
            "evidence":{"purchase_records":[r.model_copy(deep=True) for r in rows],
                "invalid_date_records":[r.model_copy(deep=True) for r in invalid],
                "sku_records":[r.model_copy(deep=True) for r in self._indexes["sku_master"].get(form.sku_code,[])],
                "stockist_records":[r.model_copy(deep=True) for r in self._indexes["stockist_master"].get(form.stockist_code,[])]},
            "data_snapshot":json.loads(json.dumps(self._snapshot))}

    def scheme_catalog(self) -> dict:
        from agent.scheme_register import registered_schemes, POLICY_SOURCE
        return {"schemes":registered_schemes(),"policy_source":dict(POLICY_SOURCE),
                "skus":[r.model_dump() for r in self._tables["sku_master"] if r.provisional_analysis_included],
                "stockists":[r.model_dump() for r in self._tables["stockist_master"] if r.provisional_analysis_included]}

    def return_rate_trend(self) -> dict:
        from agent.rules import quarterly_return_rates
        return {**quarterly_return_rates(self._tables["expiry_claims"],self._tables["primary_sales"],self._tables["sku_master"]),
                "data_snapshot":json.loads(json.dumps(self._snapshot))}

    def savings_opportunities(self) -> dict:
        from agent.rules import expiry_prevention_opportunity, credit_review_opportunity, scheme_efficiency_opportunity
        trend = self.return_rate_trend()
        return {"model_calls":0,"expiry":expiry_prevention_opportunity(trend),
            "credits":credit_review_opportunity(self._tables["expiry_claims"]),
            "schemes":scheme_efficiency_opportunity(trend,self._tables["primary_sales"],self._tables["sku_master"]),
            "data_snapshot":json.loads(json.dumps(self._snapshot)),
            "confirmed_savings_inr":None,"validated_opportunity_inr":None,"realised_benefit_inr":None,
            "other_opportunities":[
                {"id":"allocation","title":"Recover contribution through stock allocation","owner":"Supply Chain / Sales / Finance","workflow":"stock",
                 "formula":"Unique additional fulfilled paid packs × contribution per pack − freight, handling and incremental expiry cost.",
                 "missing":["Confirmed unmet paid demand and later fulfilment","Actual contribution per pack","Approved CDC movement, freight and handling costs"],
                 "action":"Validate live demand before using the stock workflow's CDC scenarios. A transfer is not itself a financial benefit."},
                {"id":"operations","title":"Avoid storage, destruction and transport costs","owner":"Supply Chain / Finance","workflow":"stock",
                 "formula":"Avoidable invoiced costs or enforceable recoveries − corrective action costs.",
                 "missing":["Storage and destruction invoices","Transport tariffs and actual movement bills","Evidence that the charge disappears after the intervention"],
                 "action":"Review specific invoices and prevented events. Count no cost already included in an expiry or allocation benefit."},
                {"id":"processing","title":"Reduce repeated claim processing","owner":"Finance / C&F operations","workflow":"claims",
                 "formula":"Measured handling time avoided × avoidable hourly cost + documented fees avoided − operating costs.",
                 "missing":["Before/after handling time","Avoidable staffing or fee costs","Actual receivables and financing evidence for cash-timing benefits"],
                 "action":"Track repeated submissions and valid claim completion. Pending credit value is a liability to settle, not savings from refusing payment."}],
            "benefit_rules":["Estimated: explicit assumptions, period and evidence. Validated: Finance confirms economics and action. Realised: measured outcome after costs.",
                "No combined total: historical credit candidates, annual scenarios and contribution upside have different periods and may overlap.",
                "Assign each realised rupee to one unique claim, credit, stock or demand event, with an owner and comparison period.",
                "The supplied extracts do not contain validated/realised benefit evidence. No status or monetary benefit is invented or saved."]}

    def claim_register_summary(self) -> dict:
        """Recorded entry counts from the same rows used by claim/status lookup.

        These are extract statuses, not audit decisions or reconstructed past states.
        Ages use the latest recorded claim date, never the machine's current date.
        """
        from agent.rules import parsed_date, claim_value_summary
        included = [r for r in self._tables["expiry_claims"] if r.provisional_analysis_included]
        dates = [parsed_date(r.values.get("claim_date")) for r in included]
        cutoff = max((d for d in dates if d is not None),default=None)
        by_status = defaultdict(list)
        by_id = defaultdict(list)
        for row in included:
            by_status[row.values.get("status","").strip() or "Not recorded"].append(row)
            by_id[row.values.get("claim_no","")].append(row)
        pending = [r for r in included if r.values.get("status","").strip().casefold()=="pending"]
        aged, unknown = [], []
        for row in pending:
            claimed = parsed_date(row.values.get("claim_date"))
            if claimed is None or cutoff is None: unknown.append(row)
            elif (cutoff-claimed).days>30: aged.append(row)
        ordered = sorted(pending,key=lambda r:(r.values.get("claim_date") if parsed_date(r.values.get("claim_date")) else "9999",r.source_row))
        oldest = ordered[:25]
        valuation = claim_value_summary(pending,self._tables.get("sku_master",[]))
        values_by_row = {entry["source_row"]:entry for entry in valuation["entries"]}
        return {"included_entries":len(included),"raw_entries":len(self._tables["expiry_claims"]),
            "excluded_repeat_entries":len(self._tables["expiry_claims"])-len(included),
            "ambiguous_or_missing_id_entries":sum(len(rows) for key,rows in by_id.items() if not key or len(rows)>1),
            "statuses":[{"status":status,"count":len(rows),"source_file":"expiry_claims.csv","source_rows":[r.source_row for r in rows]} for status,rows in sorted(by_status.items())],
            "pending_entries":len(pending),"pending_age_cutoff":cutoff.isoformat() if cutoff else None,
            "pending_over_30_entries":len(aged),"pending_unknown_age_entries":len(unknown),
            "pending_over_30_source_rows":[r.source_row for r in aged],
            "pending_valuation":valuation,
            "pending_records":[{"record":r.model_copy(deep=True),
                "age_days":(cutoff-parsed_date(r.values.get("claim_date"))).days if cutoff and parsed_date(r.values.get("claim_date")) else None,
                "valuation":values_by_row.get(r.source_row)} for r in ordered],
            "over_30_valuation":claim_value_summary(aged,self._tables.get("sku_master",[])),
            "oldest_pending_records":[r.model_copy(deep=True) for r in oldest],
            "data_snapshot":json.loads(json.dumps(self._snapshot)),
            "assumptions":["Counts describe provisionally included register entries, not approved/rejected audit outcomes. Flagged repeats are excluded, not deleted.",
                "Recorded status is the supplied extract's status; historical state transitions are unavailable.",
                "Pending age uses recorded claim_date through the latest recorded claim date. Receipt dates are unverified; over 30 days is a review signal, not a proven SLA breach.",
                "The table shows up to 25 oldest pending entries; all-entry counts and source row lists are computed before this display limit."]}

    def form_evidence(self, form: ClaimForm) -> dict:
        values = {key: str(value) for key, value in form.model_dump(mode="json", exclude_none=True).items()}
        evidence = self._claim_links(values)
        # A submitted ID must not hide the existing register entry or its credit.
        evidence["claim_number_records"] = self._indexes["expiry_claims"].get(values.get("claim_no", ""), [])
        warnings = [
            "Submitted form values are unverified assertions, not CSV records or a registered new claim. Only trim/case normalization is applied to identifiers.",
            "Normalized discovery copies are provisional; raw exact repeats are flagged, not deleted.",
            "Dates describe static extracts, not live ERP coverage. A new request can be newer than the supplied ledger.",
            "Related records include earlier/later claims. Existing claim numbers require status/resubmission review; no claim or credit is created.",
        ]
        for label in ("batch_records", "sku_records", "stockist_records", "invoice_records"):
            if not evidence[label]:
                warnings.append(f"No {label} found for the submitted reference in the supplied extract.")
        return {"status": "evidence_retrieved", "submitted_claim": SubmittedClaim(values=values),
                "evidence": {label: [r.model_copy(deep=True) for r in rows] for label, rows in evidence.items()},
                "data_snapshot": json.loads(json.dumps(self._snapshot)), "warnings": warnings}

    def search_claims(self, query: ClaimSearch) -> dict:
        """Resolve invoice-linked identities and surface history; never choose a claim."""
        invoice_rows = self._indexes["primary_sales"].get(query.original_invoice_ref, []) if query.original_invoice_ref else []
        matching = [r for r in invoice_rows if r.values.get("batch_no") == query.batch_no
                    and (not query.stockist_code or r.values.get("stockist_code") == query.stockist_code)]
        identities = sorted({self._identity(r) for r in matching if r.provisional_analysis_included})
        exact_rows, related_rows = [], []
        for row in self._tables["expiry_claims"]:
            values = row.values
            if values.get("batch_no") != query.batch_no or query.stockist_code and values.get("stockist_code") != query.stockist_code:
                continue
            if query.original_invoice_ref and values.get("original_invoice_ref") == query.original_invoice_ref:
                exact_rows.append(row)
            elif query.original_invoice_ref and self._identity(row) in identities:
                related_rows.append(row)
            elif not query.original_invoice_ref and values.get("stockist_code") == query.stockist_code:
                related_rows.append(row)
        candidates = [r for r in [*exact_rows, *related_rows] if r.provisional_analysis_included]
        matched_claims = "; ".join(
            f"{r.values.get('claim_no') or 'Claim number unavailable'} (claim date: {r.values.get('claim_date') or 'not recorded'})"
            for r in candidates
        )
        stockists = {identity[0] for identity in identities}
        stockists.update(r.values.get("stockist_code", "") for r in exact_rows)
        if query.stockist_code:
            stockists.add(query.stockist_code)
        batches = self._indexes["batch_master"].get(query.batch_no, [])
        skus = {r.values.get("sku_code", "") for r in [*matching, *batches]}
        evidence = {
            "invoice_records": invoice_rows, "matching_invoice_records": matching,
            "batch_records": batches,
            "sku_records": [r for code in sorted(skus) for r in self._indexes["sku_master"].get(code, [])],
            "stockist_records": [r for code in sorted(stockists) for r in self._indexes["stockist_master"].get(code, [])],
            "exact_invoice_claim_records": exact_rows, "related_claim_records": related_rows,
        }
        warnings = [
            "Read-only history search. Candidates are not a new claim, duplicate-payment finding or approval.",
            "Invoice-linked stockist identity comes from ledger records, not sender-name authentication; confirm the sender before acting.",
            "Quantity units, claim date/category and exact claimed expiry are not required for history lookup. They remain necessary for any later new-claim audit.",
            "Missing claims in an incomplete/static extract do not prove no earlier submission exists. Ask for a prior claim ID or an updated register when needed.",
        ]
        if query.original_invoice_ref and not matching:
            warnings.append("No invoice line matches all supplied invoice/batch/stockist references. Do not substitute another stockist or a batch-only match.")
        return {
            "status": "claim_search_complete",
            "message": f"Found {len(candidates)} matching claim record(s) in the supplied register: {matched_claims}. Select Review beside a claim number to see its recorded data and audit findings. A matching record alone does not establish a duplicate claim." if candidates else "No matching claim found in the supplied register. Review the invoice evidence, request the previous claim number or obtain an updated register.",
            "evidence": {key: [r.model_copy(deep=True) for r in rows] for key, rows in evidence.items()},
            "data_snapshot": json.loads(json.dumps(self._snapshot)), "warnings": warnings,
            "claim_search": {
                "query": query.model_dump(exclude_none=True),
                "invoice_identities": [dict(zip(("stockist_code", "cnf_code", "sku_code", "batch_no"), identity)) for identity in identities],
                "candidates": [{"source_file": r.source_file, "source_row": r.source_row, "values": dict(r.values),
                                "match_basis": "invoice_and_batch" if r in exact_rows else "related_stockist_batch"} for r in candidates],
            },
        }

    def lookup_invoice(self, invoice_ref: str, batch_no: str) -> dict:
        rows = self._indexes["primary_sales"].get(identifier(invoice_ref), [])
        matching = [r for r in rows if r.values.get("batch_no") == identifier(batch_no)]
        return {"found": any(r.provisional_analysis_included for r in matching),
                "invoice_records": [r.model_dump() for r in rows],
                "matching_invoice_records": [r.model_dump() for r in matching],
                "warning": "Recorded billing identity is not sender authentication. No invoice quantities have been reconciled against returns."}

    def stock_evidence(self, snapshot_date: str | None = None) -> dict:
        """Load the inventory extension only for stock requests; use the same manifest."""
        if self._stock_cache is None:
            try:
                raw = (self._directory / "cnf_stock_snapshot.csv").read_bytes()
                digest = hashlib.sha256(raw).hexdigest()
                if digest != self._manifest["files"]["cnf_stock_snapshot"]["cleaned_sha256"]:
                    raise ValueError("Inventory does not match manifest")
                records = []
                for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
                    if row["source_file"] != "cnf_stock_snapshot.csv":
                        raise ValueError("Invalid inventory provenance")
                    records.append(SourceRecord(source_file=row["source_file"], source_row=int(row["source_row"]),
                        values={k:v for k,v in row.items() if k not in META},
                        provisional_analysis_included=row["provisional_analysis_included"] == "true",
                        exact_duplicate_of_source_row=int(row["exact_duplicate_of_source_row"]) if row["exact_duplicate_of_source_row"] else None,
                        normalized_duplicate_of_source_row=int(row["normalized_duplicate_of_source_row"]) if row["normalized_duplicate_of_source_row"] else None))
                self._stock_cache = (records, digest)
            except (OSError, ValueError, KeyError, TypeError, csv.Error) as err:
                raise EvidenceUnavailable("Inventory bundle is missing or invalid; package the manifest-validated inventory CSV.") from err
        records, digest = self._stock_cache
        dates = sorted({r.values["snapshot_date"] for r in records})
        selected = snapshot_date or (dates[-1] if dates else None)
        locations = {}
        for row in records:
            locations.setdefault(row.values["cnf_code"], set()).add(row.values.get("cnf_city", ""))
        snapshot = json.loads(json.dumps(self._snapshot))
        snapshot["cleaned_sha256"]["cnf_stock_snapshot.csv"] = digest
        return {"evidence": {"inventory_records":[r.model_copy(deep=True) for r in records if r.values["snapshot_date"] == selected],
                    "sku_records":[r.model_copy(deep=True) for r in self._tables["sku_master"]],
                    "batch_records":[r.model_copy(deep=True) for r in self._tables["batch_master"]]},
                "data_snapshot":snapshot, "available_dates":dates,"snapshot_date":selected,
                "locations":{code:sorted(cities) for code,cities in locations.items()}}

    def fefo_review(self, cnf_code: str = '', sku_code: str = '', batch_no: str = '',
                    month: str = '', page: int = 1, page_size: int = 25) -> dict:
        """Present the existing reproducible FEFO screen; never rerun it per request.

        All four report input hashes must match the validated bundle. This is a
        historical signal view, not the current stock/transfer eligibility screen.
        """
        stock = self.stock_evidence()
        if self._fefo_cache is None:
            try:
                raw = (self._directory.parent / 'fefo_check.json').read_bytes()
                report = json.loads(raw)
                for name in ('primary_sales', 'cnf_stock_snapshot', 'batch_master', 'sku_master'):
                    if report['cleaned_source_sha256'][name] != self._manifest['files'][name]['cleaned_sha256']:
                        raise ValueError('FEFO report inputs changed')
                if any(not isinstance(report[k], list) for k in ('signals','aging_only','excluded_repeated_grain_pairs')) or not isinstance(report['screened_source_rows_by_cnf'], dict):
                    raise ValueError('Missing screening rows')
                self._fefo_cache = (report, hashlib.sha256(raw).hexdigest())
            except (OSError, ValueError, KeyError, TypeError) as err:
                raise EvidenceUnavailable('Historical FEFO evidence is missing or stale. Regenerate discovery/check_fefo.py against the validated bundle.') from err
        report, report_hash = self._fefo_cache
        cnf_code, sku_code, batch_no = map(identifier, (cnf_code, sku_code, batch_no))
        all_rows = report['signals']
        rows = [r for r in all_rows if (not cnf_code or r['cnf_code'] == cnf_code)
                and (not sku_code or r['sku_code'] == sku_code)
                and (not batch_no or batch_no in (r['sold_batch'], r['earlier_batch']))
                and (not month or r['invoice_date'].startswith(month))]
        rows = sorted(rows, key=lambda r:(r['invoice_date'], r['sales_source_row'], r['earlier_batch']))
        total = len(rows)
        page = min(max(1, page), max(1, (total + page_size - 1) // page_size))
        cities = {code:', '.join(names) for code,names in stock['locations'].items()}
        products = {r.values['sku_code']:r.values.get('product_description','')
                    for r in self._tables['sku_master'] if r.provisional_analysis_included}
        sales = {r.source_row:r for r in self._tables['primary_sales']}
        inventory = {r.source_row:r for r in self._stock_cache[0]}
        cases = []
        try:
            for row in rows[(page-1)*page_size:page*page_size]:
                supply = sales[row['sales_source_row']]
                before, after = (inventory[row[k]] for k in ('before_stock_source_row','after_stock_source_row'))
                if any(supply.values[k] != row[k] for k in ('invoice_no','invoice_date','cnf_code','sku_code')) or supply.values['batch_no'] != row['sold_batch']:
                    raise ValueError('FEFO supply reference mismatch')
                for snapshot, date_key, qty_key in ((before,'previous_snapshot','before_packs'),(after,'following_snapshot','after_packs')):
                    if any(snapshot.values[k] != row[k] for k in ('cnf_code','sku_code')) or snapshot.values['batch_no'] != row['earlier_batch'] or snapshot.values['snapshot_date'] != row[date_key] or snapshot.values['qty_on_hand_packs'] != row[qty_key]:
                        raise ValueError('FEFO snapshot reference mismatch')
                masters = [r for code in (row['sold_batch'],row['earlier_batch'])
                           for r in self._indexes['batch_master'].get(code, [])]
                masters += self._indexes['sku_master'].get(row['sku_code'], [])
                cases.append({**row, 'city':cities.get(row['cnf_code'],row['cnf_code']),
                    'product':products.get(row['sku_code'],row['sku_code']),
                    'source_records':[r.model_dump(mode='json') for r in (supply,before,after,*masters)],
                    'why_flagged':'A later-expiring batch was supplied while an earlier-expiring batch had positive stock in both adjacent snapshots, with a positive remainder after observed outward supply and conservative shelf-life screens.',
                    'next_steps':['Check WMS pick/proposal timestamps and actual dispatch availability.',
                        'Check warehouse holds, quarantine, unobserved movements and stock reconciliation.',
                        'Confirm any supervisor override or written batch-specific exception.']})
        except (KeyError, ValueError, TypeError) as err:
            raise EvidenceUnavailable('Historical FEFO case references do not match the validated source records.') from err
        return {'model_calls':0, 'period':{'from':'2026-04-01','to':'2026-09-30'},
            'summary':{'signal_pairs':total,'distinct_sales_rows':len({r['sales_source_row'] for r in rows}),
                'distinct_invoice_sku':len({(r['invoice_no'],r['sku_code']) for r in rows}),
                'affected_locations':len({r['cnf_code'] for r in rows}),
                'all_signal_pairs':len(all_rows),'aging_only_pairs':len(report['aging_only']),
                'excluded_repeated_grain_pairs':len(report['excluded_repeated_grain_pairs'])},
            'filters':{'cnf_code':cnf_code,'sku_code':sku_code,'batch_no':batch_no,'month':month},
            'options':{'locations':[{'code':code,'city':cities.get(code,code)} for code in sorted(report['screened_source_rows_by_cnf'])],
                'skus':[{'code':code,'product':products.get(code,code)} for code in sorted({r['sku_code'] for r in all_rows})],
                'months':sorted({r['invoice_date'][:7] for r in all_rows})},
            'page':page,'page_size':page_size,'cases':cases,
            'policy_reference':'C&F agreement clause 6.3 and Schedule 2.3; trade policy §7.1.',
            'limits':['Each signal pair is one supplied row versus one earlier batch; pairs may overlap.',
                'Monthly snapshots cannot prove actual availability at the picking time or a contractual breach.',
                'Earlier stock passes a conservative 60-day and 60% remaining shelf-life screen; the exact total-life denominator still needs agreement.',
                'Aging-only and ambiguous repeated-grain pairs are excluded from the potential-exception table.',
                'No FIFO conclusion is possible without receipt/GRN history. No loss, savings or approval is inferred.'],
            'data_snapshot':{**stock['data_snapshot'],'fefo_report_sha256':report_hash}}

    def find_purchase_candidates(self, product_text: str, purchase_month: str,
                                 stockist_code: str | None = None, stockist_name: str | None = None) -> dict:
        """Product prefix/strength + month candidates. Never infer returned-goods identity."""
        if not re.fullmatch(r'\d{4}-(?:0[1-9]|1[0-2])', purchase_month):
            raise ValueError('An explicit YYYY-MM purchase month is required')
        normalize = lambda text: ' '.join(text.split()).casefold()
        stockists = [r for r in self._tables['stockist_master'] if r.provisional_analysis_included and (
            identifier(r.values.get('stockist_code', '')) == identifier(stockist_code) if stockist_code else
            bool(stockist_name) and normalize(r.values.get('stockist_name', '')) == normalize(stockist_name))]
        tokens = re.findall(r'[a-z]+|\d+', product_text.casefold())
        words = [t for t in tokens if t.isalpha() and t not in {'mg', 'ml', 'tab', 'tabs', 'tablet', 'tablets', 'strip', 'strips', 'syrup', 'syp', 'capsule', 'capsules'}]
        strengths = {t for t in tokens if t.isdigit()}
        products = []
        for r in self._tables['sku_master']:
            if not r.provisional_analysis_included or not words:
                continue
            master = re.findall(r'[a-z]+|\d+', r.values.get('product_description', '').casefold())
            if all(any(m == w or len(w) >= 4 and m.startswith(w) for m in master) for w in words) and strengths.issubset(set(master)):
                products.append(r)
        skus = {r.values['sku_code']: r for r in products}
        matches, excluded = [], 0
        for stockist in stockists:
            for row in self._purchases_by_stockist_month.get((stockist.values['stockist_code'], purchase_month), []):
                if row.values.get('sku_code') not in skus:
                    continue
                if not row.provisional_analysis_included:
                    excluded += 1
                    continue
                batch = [b for b in self._indexes['batch_master'].get(identifier(row.values.get('batch_no', '')), [])
                         if b.provisional_analysis_included and b.values.get('sku_code') == row.values.get('sku_code')]
                matches.append({'invoice': row.model_dump(), 'product': skus[row.values['sku_code']].model_dump(),
                                'batch_records': [b.model_dump() for b in batch],
                                'can_use_in_draft': len(batch) == 1 and not row.normalized_duplicate_of_source_row})
        matches.sort(key=lambda item: (item['invoice']['values'].get('invoice_date', ''), item['invoice']['source_row']))
        return {'query': {'product_text': product_text, 'purchase_month': purchase_month,
                         'stockist_code': stockist_code, 'stockist_name': stockist_name},
                'stockist_candidates': [r.model_dump() for r in stockists],
                'sku_candidates': [r.model_dump() for r in products],
                'candidates': matches[:50], 'total_candidates': len(matches),
                'omitted_candidates': max(0, len(matches)-50), 'excluded_repeat_rows': excluded,
                'requires_confirmation': True,
                'message': 'Possible purchases only. Confirm stockist identity and the batch on the returned goods before using an invoice/batch. Quantity was not converted and no claim audit has run.' if stockists else
                           'A stockist code or exact master-name match is needed before searching customer purchases. Sender names are hints, not authentication.',
                'data_snapshot': json.loads(json.dumps(self._snapshot))}

    def find_claims_by_stockist_name(self, stockist_name: str, batch_no: str) -> dict:
        """Exact display-name candidates only. Never authenticate or select a stockist."""
        name = " ".join(stockist_name.split()).casefold()
        matches = [row for row in self._tables["stockist_master"]
                   if row.provisional_analysis_included
                   and " ".join(row.values.get("stockist_name", "").split()).casefold() == name]
        groups = []
        for row in matches:
            result = self.search_claims(ClaimSearch(batch_no=batch_no, stockist_code=row.values["stockist_code"]))
            groups.append({"stockist": row.model_dump(), "candidates": result["claim_search"]["candidates"]})
        return {"stockist_name": stockist_name, "batch_no": identifier(batch_no),
                "requires_stockist_confirmation": True, "stockist_candidates": groups,
                "data_snapshot": json.loads(json.dumps(self._snapshot)),
                "warning": "Display names and mailbox hints do not authenticate the sender. Confirm stockist code/city before reviewing the candidate. Recorded credit issuance does not prove receipt."}

    def lookup_batch(self, batch_no: str) -> dict:
        rows = self._indexes["batch_master"].get(identifier(batch_no), [])
        codes = {r.values.get("sku_code", "") for r in rows}
        return {"found": any(r.provisional_analysis_included for r in rows),
                "batch_records": [r.model_dump() for r in rows],
                "sku_records": [r.model_dump() for code in sorted(codes) for r in self._indexes["sku_master"].get(code, [])],
                "warning": "Master dates and pack definitions are source facts; claimed dates and unit equivalence still need comparison and confirmation."}

    def batch_intelligence(self, batch_no: str) -> dict:
        """Trace one exact batch through the same validated masters and ledgers."""
        code = identifier(batch_no)
        master = self.lookup_batch(code)
        sales = sorted(self._batch_history["primary_sales"].get(code, []), key=lambda row: (row.values.get("invoice_date") or "9999", row.source_row))
        claims = sorted(self._batch_history["expiry_claims"].get(code, []), key=lambda row: (row.values.get("claim_date") or "9999", row.source_row))
        batches = [r for r in self._indexes["batch_master"].get(code, []) if r.provisional_analysis_included]
        included_history = [r for r in [*sales, *claims] if r.provisional_analysis_included]
        sku_codes = {r.values.get("sku_code", "") for r in [*batches, *included_history]} - {""}
        stockists = {r.values.get("stockist_code", "") for r in [*sales, *claims]} - {""}
        sku_rows = [r for sku in sorted(sku_codes) for r in self._indexes["sku_master"].get(sku, [])]
        evidence = {"batch_records": master["batch_records"],
                    "sku_records": [r.model_dump() for r in sku_rows],
                    "sales_records": [r.model_dump() for r in sales],
                    "claim_records": [r.model_dump() for r in claims],
                    "stockist_records": [r.model_dump() for stockist in sorted(stockists) for r in self._indexes["stockist_master"].get(stockist, [])]}
        any_records = bool(master["batch_records"] or sales or claims)
        unique_master = len(batches) == 1 and len(sku_codes) == 1 and len([r for r in sku_rows if r.provisional_analysis_included]) == 1
        status = "batch_found" if unique_master else "batch_needs_review" if any_records else "batch_not_found"
        warnings = ["Static supplied records; observed primary supply is not current stock, consumption or remaining return entitlement.",
                    "Related claims across stockists are history, not proof of duplicate credit. Recorded credit issuance does not establish receipt.",
                    "Flagged repeat rows are retained with provenance and excluded from the default view; no CSV rows are deleted."]
        if status == "batch_needs_review":
            warnings.append("Master identity is missing or ambiguous, or related SKU references conflict. Do not infer a verified product or expiry; inspect the source rows.")
        return {"status": status, "evidence": evidence,
                "batch_summary": {"batch_no": code,
                    "sales_rows": len(sales), "included_sales_rows": sum(r.provisional_analysis_included for r in sales),
                    "claim_rows": len(claims), "included_claim_rows": sum(r.provisional_analysis_included for r in claims)},
                "data_snapshot": json.loads(json.dumps(self._snapshot)), "warnings": warnings}

    def claim_evidence(self, claim_no: str) -> dict:
        """Collect records, without interpreting repeated claims as duplicate payments."""
        claims = self._indexes["expiry_claims"].get(identifier(claim_no), [])
        evidence = {"claim_records": claims}
        candidates = [r for r in claims if r.provisional_analysis_included]
        status = "record_not_found" if not claims else "needs_information"
        warnings = [
            "Normalized discovery copies are provisional; raw exact repeats are flagged, not deleted.",
            "Dates describe the supplied extracts, not live ERP coverage or an as-of historical reconstruction.",
            "No policy checks or credit approval have been performed.",
        ]
        if not claims:
            warnings.append("Claim not found in the supplied extract; this does not establish that it never existed.")
        elif len(candidates) != 1:
            warnings.append("Claim ID does not resolve to exactly one provisionally included record; no row was chosen.")
        else:
            claim = candidates[0]
            values = claim.values
            status = "evidence_retrieved"
            evidence.update(self._claim_links(values, exclude_claim_no=values["claim_no"]))
            for label in ("batch_records", "sku_records", "stockist_records", "invoice_records"):
                if not evidence[label]:
                    warnings.append(f"No {label} found for the recorded reference in the supplied extract.")
            warnings.append("Invoice references and same-identity supply are candidates, not reconciled quantities. Related claims include earlier/later records and do not prove duplicate credit.")
        # Return detached values: callers cannot mutate the process-wide cached data.
        return {"status": status, "evidence": {
            label: [r.model_copy(deep=True) for r in rows] for label, rows in evidence.items()
        }, "data_snapshot": json.loads(json.dumps(self._snapshot)), "warnings": warnings}


@lru_cache(maxsize=1)
def get_evidence_store() -> EvidenceStore:
    directory = Path(os.environ.get("SANKALP_DATA_DIR", Path(__file__).resolve().parents[2] / "discovery" / "cleaned"))
    return EvidenceStore(directory)
