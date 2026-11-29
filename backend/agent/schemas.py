"""Request and response contracts for the deterministic workflow controller."""
import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from agent.extraction import ExtractionReport

Mode = Literal["claims", "stock", "schemes", "batch"]
Code = Annotated[str, Field(strict=True, min_length=1, max_length=200)]


class ClaimForm(BaseModel):
    """One asserted claim line. Codes identify records; names do not authenticate them."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    claim_no: Code | None = None
    stockist_code: Code
    cnf_code: Code
    sku_code: Code
    batch_no: Code
    claim_date: date
    claim_type: Literal["Near expiry", "Expired", "Breakage in transit", "Short supply"]
    qty_claimed: int = Field(strict=True, gt=0)
    quantity_unit: Literal["packs"] = "packs"
    expiry_date_as_claimed: date | None = None
    original_invoice_ref: Code | None = None
    claim_value_inr: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False, max_digits=18, decimal_places=2)

    @field_validator("claim_no", "stockist_code", "cnf_code", "sku_code", "batch_no", "original_invoice_ref", mode="before")
    @classmethod
    def normalize_codes(cls, value, info):
        if isinstance(value, str):
            value = value.strip().upper()
            if not value and info.field_name in {"claim_no", "original_invoice_ref"}:
                return None
        return value

    @field_validator("claim_date", "expiry_date_as_claimed", mode="before")
    @classmethod
    def require_iso_dates(cls, value, info):
        if value in (None, "") and info.field_name == "expiry_date_as_claimed":
            return None
        if type(value) is date or isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return value
        raise ValueError("Use an ISO date: YYYY-MM-DD.")

    @field_validator("claim_value_inr", mode="before")
    @classmethod
    def validate_amount(cls, value):
        if value == "":
            return None
        if isinstance(value, bool):
            raise ValueError("Amount must be a nonnegative decimal, not a boolean.")
        return value


class SubmittedClaim(BaseModel):
    """Unverified request values, kept separate from source CSV records."""
    values: dict[str, str]


class ClaimSearch(BaseModel):
    """Read-only history lookup; dates, quantities and units are not required."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    batch_no: Code
    original_invoice_ref: Code | None = None
    stockist_code: Code | None = None

    @field_validator("batch_no", "original_invoice_ref", "stockist_code", mode="before")
    @classmethod
    def normalize_codes(cls, value, info):
        if isinstance(value, str):
            value = value.strip().upper()
            if not value and info.field_name != "batch_no":
                return None
        return value

    @model_validator(mode="after")
    def require_identity_anchor(self):
        if not self.original_invoice_ref and not self.stockist_code:
            raise ValueError("Supply an invoice reference or stockist code with the batch; batch alone cannot identify a stockist.")
        return self


class SchemeForm(BaseModel):
    """One proposed order; dates and quantities are assertions, not billing records."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    scheme_code: Code
    stockist_code: Code
    sku_code: Code
    invoice_date: date
    paid_packs: int = Field(strict=True, gt=0, le=1000000000)
    proposed_free_packs: int | None = Field(default=None, strict=True, ge=0, le=1000000000)

    @field_validator("scheme_code", "stockist_code", "sku_code", mode="before")
    @classmethod
    def normalize_codes(cls, value):
        return value.strip().upper() if isinstance(value,str) else value

    @field_validator("invoice_date", mode="before")
    @classmethod
    def iso_invoice_date(cls, value):
        if type(value) is date or isinstance(value,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
            return value
        raise ValueError("Use an ISO invoice date: YYYY-MM-DD.")


class StockOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_date: date | None = None
    excess_cover_months: Decimal = Field(default=Decimal("2"), ge=2, le=24, allow_inf_nan=False)
    near_expiry_days: int = Field(default=180, strict=True, ge=30, le=730)

    @field_validator("snapshot_date", mode="before")
    @classmethod
    def iso_snapshot_date(cls, value):
        if value is None or type(value) is date or isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return value
        raise ValueError("Snapshot date must be YYYY-MM-DD or null for latest.")


class WorkflowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    mode: Mode
    input_kind: Literal["form", "record", "email", "claim_search"]
    fields: dict[str, Any] = Field(default_factory=dict)
    record_id: str | None = Field(default=None, min_length=1, max_length=200)
    email_text: str | None = Field(default=None, min_length=1, max_length=50000)
    sender_name: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_input(self):
        if self.mode == "batch" and self.input_kind != "record":
            raise ValueError("Batch lookup requires record input with an exact batch number.")
        if self.sender_name is not None and self.input_kind != "email":
            raise ValueError("Sender name is an unverified email context hint only.")
        if self.input_kind == "form":
            if not self.fields or self.record_id is not None or self.email_text is not None:
                raise ValueError("Form input requires fields only.")
            if self.mode == "claims":
                self.fields = ClaimForm.model_validate(self.fields).model_dump(mode="json", exclude_none=True)
            elif self.mode == "stock":
                self.fields = StockOptions.model_validate(self.fields).model_dump(mode="json")
            elif self.mode == "schemes":
                self.fields = SchemeForm.model_validate(self.fields).model_dump(mode="json", exclude_none=True)
        elif self.input_kind == "claim_search":
            if self.mode != "claims" or not self.fields or self.record_id is not None or self.email_text is not None:
                raise ValueError("Claim search requires claims mode and lookup fields only.")
            self.fields = ClaimSearch.model_validate(self.fields).model_dump(mode="json", exclude_none=True)
        elif self.input_kind == "record":
            if self.record_id is None or self.fields or self.email_text is not None:
                raise ValueError("Record input requires record_id only.")
        elif self.mode != "claims" or self.email_text is None or self.fields or self.record_id is not None:
            raise ValueError("Email input requires claims mode and email_text only.")
        return self


class ClaimAssessment(BaseModel):
    record_screening: Literal["records_passed", "potential_rejection", "human_review"]
    passed_checks: int
    record_check_count: int
    conflict_rule_ids: list[str] = Field(default_factory=list)
    review_rule_ids: list[str] = Field(default_factory=list)
    reasons: list[str]
    document_readiness: Literal["awaiting_evidence"] = "awaiting_evidence"
    document_requests: list[str]
    next_action: str
    final_decision: Literal["not_issued"] = "not_issued"


class WorkflowResponse(BaseModel):
    request_id: str
    mode: Mode
    status: Literal["not_implemented", "evidence_retrieved", "record_not_found", "needs_information", "potential_conflict", "extraction_ready", "extraction_invalid", "extraction_unavailable", "claim_search_complete", "batch_found", "batch_not_found", "batch_needs_review", "stock_review_ready", "stock_snapshot_not_found", "scheme_review_ready"]
    message: str
    next_owner: str
    model_calls: int = 0
    executed_nodes: list[str]
    evidence: dict[str, list["SourceRecord"]] = Field(default_factory=dict)
    data_snapshot: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    checks: list["RuleCheck"] = Field(default_factory=list)
    claim_assessment: ClaimAssessment | None = None
    submitted_claim: SubmittedClaim | None = None
    email_extraction: ExtractionReport | None = None
    claim_search: dict[str, Any] | None = None
    batch_summary: dict[str, Any] | None = None
    stock_review: dict[str, Any] | None = None
    scheme_review: dict[str, Any] | None = None


class EvidenceReference(BaseModel):
    source_kind: Literal["csv", "user_form"] = "csv"
    source_file: str | None = None
    source_row: int | None = None
    input_reference: str | None = None


class RuleCheck(BaseModel):
    rule_id: str
    outcome: Literal["pass", "conflict", "needs_review"]
    message: str
    policy_reference: str
    sources: list[EvidenceReference] = Field(default_factory=list)
    calculations: dict[str, str] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)


class SourceRecord(BaseModel):
    """Values are from the normalized copy; row numbers refer to the original CSV."""
    source_file: str
    source_row: int
    values: dict[str, str]
    provisional_analysis_included: bool
    exact_duplicate_of_source_row: int | None = None
    normalized_duplicate_of_source_row: int | None = None
