// No provider key, business rule or model call belongs in browser code.
const base = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
export type ClaimType = 'Near expiry' | 'Expired' | 'Breakage in transit' | 'Short supply';
export type ClaimFields = {
  claim_no?: string; stockist_code: string; cnf_code: string; sku_code: string;
  batch_no: string; claim_date: string; claim_type: ClaimType; qty_claimed: number;
  quantity_unit: 'packs'; expiry_date_as_claimed?: string;
  original_invoice_ref?: string; claim_value_inr?: string;
};
export type ReviewRequest = { mode: 'claims'; input_kind: 'form'; fields: ClaimFields }
  | { mode: 'claims'; input_kind: 'record'; record_id: string }
  | { mode: 'claims'; input_kind: 'claim_search'; fields: { batch_no: string; original_invoice_ref?: string; stockist_code?: string } }
  | { mode: 'claims'; input_kind: 'email'; email_text: string; sender_name?: string };
export type RequestIntent = 'new_claim' | 'status_enquiry' | 'resubmission' | 'other' | 'unclear';
export type QuotedField = { text: string; quote: string };
export type EmailLine = { line_evidence: string } & Partial<Record<keyof ClaimFields | 'product_text' | 'purchase_month', QuotedField | null>>;
export type PurchaseCandidate = { invoice: SourceRecord; product: SourceRecord; batch_records: SourceRecord[]; can_use_in_draft: boolean };
export type PurchaseCandidatesResult = {
  query: { product_text: string; purchase_month: string; stockist_code: string | null; stockist_name: string | null };
  stockist_candidates: SourceRecord[]; sku_candidates: SourceRecord[];
  candidates: PurchaseCandidate[]; total_candidates: number; omitted_candidates: number;
  excluded_repeat_rows: number; requires_confirmation: boolean; message: string;
};
export type ExtractionReport = {
  state: 'ready' | 'invalid' | 'unavailable'; provider: string; model: string;
  model_calls: number; input_tokens: number | null; output_tokens: number | null;
  warnings: string[]; extraction: { request_type: RequestIntent | 'mixed'; request_evidence: string; lines: EmailLine[] } | null;
  partial?: boolean;
  prepared_lines: { line_number: number; request_type?: RequestIntent; fields: Record<string, string | number>; missing_fields: string[]; audit_missing_fields?: string[]; issues: string[]; duplicate_of_line: number | null; mention_line_numbers?: number[];
    tool_results?: {
      error?: string;
      purchase_candidates?: PurchaseCandidatesResult;
      invoice_identity?: {
        status: 'unique' | 'needs_review'; identity: { stockist_code: string; cnf_code: string; sku_code: string } | null;
        invoice_ref: string; batch_no: string; field_conflicts: string[];
        matching_rows: SourceRecord[]; batch_records: SourceRecord[]; message: string;
      };
      find_claims_by_name?: {
        stockist_name: string; batch_no: string; requires_stockist_confirmation: boolean;
        stockist_candidates: { stockist: SourceRecord; candidates: NonNullable<ReviewResult['claim_search']>['candidates'] }[];
        warning: string;
      };
      routing?: { message: string; request_type: RequestIntent };
      lookup_claim_status?: { claim_no: string; found: boolean; ambiguous: boolean; records: SourceRecord[]; data_snapshot: ReviewResult['data_snapshot'] };
      lookup_batch?: { found: boolean; batch_records: SourceRecord[]; sku_records: SourceRecord[] };
      lookup_invoice?: { found: boolean; invoice_records: SourceRecord[]; matching_invoice_records: SourceRecord[] };
      find_existing_claims?: { message: string; claim_search: NonNullable<ReviewResult['claim_search']>; data_snapshot?: ReviewResult['data_snapshot'] };
      expiry_comparison?: { claimed_text: string; recorded_expiry_dates: string[]; outcome: string; message: string };
    };
  }[];
};
export type SourceRecord = {
  source_file: string; source_row: number; values: Record<string, string>;
  provisional_analysis_included: boolean; exact_duplicate_of_source_row: number | null;
  normalized_duplicate_of_source_row: number | null;
};
export type Reference = {
  source_kind: 'csv' | 'user_form'; source_file: string | null;
  source_row: number | null; input_reference: string | null;
};
export type RuleCheck = {
  rule_id: string; outcome: 'pass' | 'conflict' | 'needs_review'; message: string;
  policy_reference: string; sources: Reference[]; calculations: Record<string, string>; assumptions: string[];
};
export type ReviewResult = {
  request_id: string; mode: 'claims'; status: 'needs_information' | 'potential_conflict' | 'record_not_found' | 'not_implemented' | 'evidence_retrieved' | 'extraction_ready' | 'extraction_invalid' | 'extraction_unavailable' | 'claim_search_complete';
  message: string; next_owner: string; model_calls: number; executed_nodes: string[];
  evidence: Record<string, SourceRecord[]>; checks: RuleCheck[]; warnings: string[];
  claim_assessment?: {
    record_screening: 'records_passed' | 'potential_rejection' | 'human_review';
    passed_checks: number; record_check_count: number;
    conflict_rule_ids: string[]; review_rule_ids: string[]; reasons: string[];
    document_readiness: 'awaiting_evidence'; document_requests: string[];
    next_action: string; final_decision: 'not_issued';
  } | null;
  submitted_claim: { values: Record<string, string> } | null;
  email_extraction?: ExtractionReport | null;
  claim_search?: {
    query: Record<string,string>;
    invoice_identities: {stockist_code:string;cnf_code:string;sku_code:string;batch_no:string}[];
    candidates: {source_file:string;source_row:number;values:Record<string,string>;match_basis:string}[];
  } | null;
  data_snapshot: { date_ranges?: Record<string, { field: string; min: string | null; max: string | null }>; [key: string]: unknown };
};

export class ApiError extends Error {
  constructor(message: string, public fields: Record<string, string> = {}, public result?: ReviewResult) { super(message); }
}

export async function reviewClaim(request: ReviewRequest, signal: AbortSignal): Promise<ReviewResult> {
  let response: Response;
  try {
    response = await fetch(`${base}/api/workflows/review`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request), signal: AbortSignal.any([signal, AbortSignal.timeout(request.input_kind === 'email' ? 90000 : 30000)]),
    });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new ApiError(error instanceof DOMException && error.name === 'TimeoutError'
      ? 'The review timed out. Check that the backend is running, then try again.'
      : 'Cannot reach the review backend. Start FastAPI on port 8000, then try again.');
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 422 && Array.isArray(body?.detail)) {
      const fields: Record<string, string> = {};
      for (const issue of body.detail) {
        const name = Array.isArray(issue.loc) ? String(issue.loc.at(-1)) : 'request';
        fields[name] = String(issue.msg || 'Invalid value');
      }
      throw new ApiError('Please correct the highlighted fields and submit again.', fields);
    }
    throw new ApiError(body?.message || body?.error || (response.status >= 500
      ? 'The review backend is unavailable. Check the backend terminal and data bundle, then retry.'
      : `The review could not be completed (HTTP ${response.status}).`), {}, body?.request_id ? body as ReviewResult : undefined);
  }
  if (!body || typeof body.request_id !== 'string' || !Array.isArray(body.checks) || !body.evidence) {
    throw new ApiError('The backend returned an unexpected response. No review result is available.');
  }
  return body as ReviewResult;
}

export async function health() {
  const response = await fetch(`${base}/api/health`);
  if (!response.ok) throw new Error('API unavailable');
  return response.json() as Promise<{ ok: boolean }>;
}

export type BatchResult = Omit<ReviewResult, 'mode' | 'status'> & {
  mode: 'batch'; status: 'batch_found' | 'batch_not_found' | 'batch_needs_review';
  batch_summary: { batch_no: string; sales_rows: number; included_sales_rows: number; claim_rows: number; included_claim_rows: number };
};

export async function getBatchIntelligence(batchNo: string, signal: AbortSignal): Promise<BatchResult> {
  let response: Response;
  try {
    response = await fetch(`${base}/api/workflows/review`, {method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({mode:'batch',input_kind:'record',record_id:batchNo}),
      signal:AbortSignal.any([signal,AbortSignal.timeout(30000)])});
  } catch (error) {
    if (signal.aborted) throw error;
    throw new ApiError('Batch lookup is unavailable. Check that the backend is running, then retry.');
  }
  const body = await response.json().catch(() => null);
  if ((!response.ok && response.status !== 404) || body?.mode !== 'batch' || !body?.batch_summary || !body?.evidence) {
    throw new ApiError(body?.error || body?.message || 'Batch lookup failed. Check the backend and validated data bundle, then retry.');
  }
  return body as BatchResult;
}

export type StockOptions = { snapshot_date: string | null; excess_cover_months: string; near_expiry_days: number };
export type StockGroup = {
  cnf_code:string; city:string; sku_code:string; product:string; source_rows:number[];
  quantity_usable:boolean; quantity_packs:string|null; outward_once_packs:string|null; cover_months:string|null;
  stockout:boolean; excess:boolean; near_expiry:boolean; scenario_excess_packs:string|null; status:string; issues:string[];
};
export type StockExposure = {cnf_code:string;city:string;sku_code:string;batch_no:string;expiry_date:string;days_to_expiry:number;
  packs_observed:string;quantity_usable:boolean;group_quantity_usable:boolean;batch_repeated:boolean;related_batch_source_rows:number[];master_pts_exposure_inr:string|null;screen:string;inventory_source_row:number;batch_source_row:number|null;sku_source_row:number|null;note:string};
export type StockSuggestion = {from_cnf:string;from_city:string;to_cnf:string;to_city:string;via:string;sku_code:string;product:string;batch_no:string;
  expiry_date:string;scenario_packs:string;remaining_days_at_cdc_plan:number;remaining_shelf_life_pct:string;donor_source_rows:number[];recipient_source_rows:number[];
  batch_source_row:number;calculation:Record<string,string>;status:string};
export type StockReview = {
  snapshot_date:string;available_dates:string[];assumptions:string[];policy_reference:string;parameters:Record<string,string|number>;
  summary:{observed_groups:number;missing_groups:number;stockout_groups:number;excess_groups:number;uncertain_quantity_groups:number;near_expiry_groups:number;
    near_expiry_known_value_inr:string|null;near_expiry_unvalued_rows:number;suggestion_count:number};
  groups:StockGroup[];near_expiry:StockExposure[];suggestions:StockSuggestion[];
  locations:{cnf_code:string;city:string;observed_skus:number;missing_skus:number;stockout_skus:number;excess_skus:number;uncertain_skus:number}[];
};
export type StockResult = Omit<ReviewResult,'mode'|'status'> & {mode:'stock';status:'stock_review_ready'|'stock_snapshot_not_found';stock_review:StockReview};
export async function getStockAllocation(options:StockOptions,signal:AbortSignal):Promise<StockResult> {
  let response:Response;
  try {response=await fetch(`${base}/api/workflows/review`,{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({mode:'stock',input_kind:'form',fields:options}),signal:AbortSignal.any([signal,AbortSignal.timeout(30000)])});}
  catch(error){if(signal.aborted)throw error;throw new ApiError('Stock review is unavailable. Check that the backend is running, then retry.');}
  const body=await response.json().catch(()=>null);
  if((!response.ok&&response.status!==404)||body?.mode!=='stock'||!body?.stock_review||!body?.evidence){
    throw new ApiError(body?.error||body?.message||'Stock review failed. Check the backend, inputs and validated inventory bundle.');
  }
  return body as StockResult;
}

export type SchemeTerms = {scheme_code:string;circular:string;tier:string;valid_from:string;valid_to:string;eligible_skus:string[];paid_ratio:number;free_ratio:number;minimum_multiplier:string;policy_page:number};
export type SchemeCatalog = {schemes:SchemeTerms[];skus:SourceRecord[];stockists:SourceRecord[];policy_source:Record<string,string>};
export type SchemeOrder = {scheme_code:string;stockist_code:string;sku_code:string;invoice_date:string;paid_packs:number;proposed_free_packs?:number};
export type SchemeResult = Omit<ReviewResult,'mode'|'status'> & {mode:'schemes';status:'scheme_review_ready';scheme_review:{
  submitted_order:SchemeOrder;registered_terms:SchemeTerms|null;policy_source:Record<string,string>;
  months:{month:string;paid_packs_observed:string|null;paid_plus_free_observed:string|null;included_rows:number;raw_rows:number;source_rows:number[]}[];
  history_issues:string[];conditional_free_packs:number|null;unrounded_ratio_result:string|null;assessment:'needs_information'|'potential_conflict';
}};
async function schemeRequest(path:string,signal:AbortSignal,order?:SchemeOrder) {
  let response:Response;
  try {response=await fetch(`${base}${path}`,{...(order?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:'schemes',input_kind:'form',fields:order})}:{}),signal:AbortSignal.any([signal,AbortSignal.timeout(30000)])});}
  catch(error){if(signal.aborted)throw error;throw new ApiError('Scheme review is unavailable. Check that the backend is running, then retry.');}
  const body=await response.json().catch(()=>null);
  if(!response.ok)throw new ApiError(body?.error||body?.message||(response.status===422?'Check the order codes, date and whole-pack quantities.':'Scheme evidence could not be loaded. Retry after checking the backend.'));
  return body;
}
export async function getSchemeCatalog(signal:AbortSignal):Promise<SchemeCatalog>{
  const body=await schemeRequest('/api/schemes/catalog',signal);
  if(!Array.isArray(body?.schemes)||!Array.isArray(body?.skus)||!Array.isArray(body?.stockists))throw new ApiError('Unexpected scheme catalog response.');
  return body;
}
export async function reviewScheme(order:SchemeOrder,signal:AbortSignal):Promise<SchemeResult>{
  const body=await schemeRequest('/api/workflows/review',signal,order);
  if(body?.status!=='scheme_review_ready'||!body?.scheme_review||!Array.isArray(body?.checks)||!body?.evidence)throw new ApiError('Unexpected scheme review response. No result is available.');
  return body;
}

export type ClaimValueSummary={known_value_inr:string|null;valued_entries:number;unvalued_source_rows:number[];entries:unknown[];basis:string};
export type ReportingPeriod={id:string;kind:'quarter'|'year'|'all';label:string;start_date:string;end_date:string;is_partial:boolean;quarter_codes:string[];paid_primary_value_inr:string|null;claim_value_inr:string|null;rate_pct:string|null;unvalued_sales_count:number;unvalued_claim_count:number;undated_sales_count:number;undated_claim_count:number};
export type OverviewResult={model_calls:number;stock:Pick<StockResult,'stock_review'|'evidence'|'data_snapshot'|'warnings'>;
  reporting_periods:ReportingPeriod[];

  return_rate:{quarters:{quarter:string;start_date:string;claim_value_inr:string;paid_primary_value_inr:string;rate_pct:string|null;claim_source_rows:number[];sales_source_rows:number[];unvalued_claim_rows:number[];unvalued_sales_rows:number[]}[];formula:string;assumptions:string[];undated_source_rows:{claims:number[];sales:number[]};data_snapshot:ReviewResult['data_snapshot']};
  claims:{included_entries:number;raw_entries:number;excluded_repeat_entries:number;ambiguous_or_missing_id_entries:number;
    statuses:{status:string;count:number;source_file:string;source_rows:number[]}[];
    pending_entries:number;pending_age_cutoff:string|null;pending_over_30_entries:number;pending_unknown_age_entries:number;
    pending_records:{record:SourceRecord;age_days:number|null;valuation:{calculations:Record<string,string>;sources:SourceRecord[]}|null}[];
    pending_over_30_source_rows:number[];pending_valuation:ClaimValueSummary;over_30_valuation:ClaimValueSummary;oldest_pending_records:SourceRecord[];data_snapshot:ReviewResult['data_snapshot'];assumptions:string[]};
  schemes:{registered_count:number;valid_on_stock_date:SchemeTerms[];policy_source:Record<string,string>;note:string};
};
export async function getOverview(signal:AbortSignal):Promise<OverviewResult>{
  let response:Response;
  try{response=await fetch(`${base}/api/overview`,{signal:AbortSignal.any([signal,AbortSignal.timeout(30000)])});}
  catch(error){if(signal.aborted)throw error;throw new ApiError('Overview is unavailable. Check that the backend is running, then refresh.');}
  const body=await response.json().catch(()=>null);
  if(response.ok&&!Array.isArray(body?.reporting_periods))throw new ApiError('The running backend has not loaded reporting periods yet. Deploy or restart the latest backend, then refresh Overview.');
  if(response.ok&&!Array.isArray(body?.claims?.pending_records))throw new ApiError('Restart or deploy the latest backend to load the complete pending-claims list, then refresh Overview.');
  if(!response.ok||!body?.stock?.stock_review||!Array.isArray(body?.claims?.statuses)||!body?.schemes||!Array.isArray(body?.return_rate?.quarters)){
    throw new ApiError(body?.error||'Overview could not be loaded from the validated evidence. No cached figures are shown.');
  }
  return body;
}

export type ExpiryOpportunity={state:'scenario_available'|'needs_evidence';baseline_start:string;baseline_end:string;baseline_value_inr:string|null;annualisation_factor:string;annualised_exposure_inr:string|null;scenarios:{reduction_pct:number;annual_gross_reduction_inr:string}[];confirmed_savings_inr:null;net_benefit_inr:null;formula:string;source_quarters:unknown[];data_snapshot:ReviewResult['data_snapshot'];assumptions:string[]};

export type SavingsResult={model_calls:number;expiry:ExpiryOpportunity;
 credits:{candidate_count:number;known_review_amount_inr:string;candidates:{earlier_record:SourceRecord;later_record:SourceRecord;review_amount_inr:string}[];unresolved_source_rows:number[];confirmed_recovery_inr:null;formula:string;assumptions:string[]};
 schemes:{state:'scenario_available'|'needs_evidence';period:string;paid_primary_value_inr:string|null;known_qs_foc_value_inr:string;foc_pct_of_paid:string|null;scenarios:{reduction_percentage_points:string;annual_pts_reduction_inr:string}[];source_quarters:unknown[];foc_source_rows:number[];unvalued_source_rows:number[];net_savings_inr:null;formula:string;assumptions:string[]};
 data_snapshot:ReviewResult['data_snapshot'];confirmed_savings_inr:null;validated_opportunity_inr:null;realised_benefit_inr:null;
 other_opportunities:{id:string;title:string;owner:string;workflow:'stock'|'claims';formula:string;missing:string[];action:string}[];benefit_rules:string[]};
export async function getSavings(signal:AbortSignal):Promise<SavingsResult>{
 let response:Response;
 try{response=await fetch(`${base}/api/savings`,{signal:AbortSignal.any([signal,AbortSignal.timeout(30000)])});}
 catch(error){if(signal.aborted)throw error;throw new ApiError('Savings opportunities are unavailable. Start the backend and try again.');}
 const body=await response.json().catch(()=>null);
 if(!response.ok||!body?.expiry||!body?.credits||!body?.schemes||!Array.isArray(body?.other_opportunities))throw new ApiError(body?.error||'Savings evidence could not be loaded. No fallback estimate is shown.');
 return body;
}

export type ChatMessage={role:'user'|'assistant';content:string};
export type FefoCase={sales_source_row:number;invoice_no:string;invoice_date:string;cnf_code:string;city:string;sku_code:string;product:string;sold_batch:string;sold_expiry:string;sold_paid_plus_free_packs:string;earlier_batch:string;earlier_expiry:string;previous_snapshot:string;following_snapshot:string;before_packs:string;after_packs:string;observed_prior_outward_packs:string;scenario_remainder_packs:string;remaining_shelf_life_days:number;why_flagged:string;next_steps:string[];source_records:SourceRecord[]};
export type FefoResult={model_calls:number;period:{from:string;to:string};summary:{signal_pairs:number;distinct_sales_rows:number;distinct_invoice_sku:number;affected_locations:number;all_signal_pairs:number;aging_only_pairs:number;excluded_repeated_grain_pairs:number};options:{locations:{code:string;city:string}[];skus:{code:string;product:string}[];months:string[]};page:number;page_size:number;cases:FefoCase[];limits:string[];policy_reference:string;data_snapshot:unknown};
export async function getFefo(filters:{cnf_code:string;sku_code:string;batch_no:string;month:string;page:number},signal:AbortSignal):Promise<FefoResult>{
 const query=new URLSearchParams(Object.entries(filters).map(([key,value])=>[key,String(value)]));
 let response:Response;
 try{response=await fetch(`${base}/api/stock/fefo?${query}`,{signal:AbortSignal.any([signal,AbortSignal.timeout(30000)])});}
 catch(error){if(signal.aborted)throw error;throw new ApiError('Historical FEFO review could not be reached. Check the backend and try again.');}
 const body=await response.json().catch(()=>null);
 if(response.status===404)throw new ApiError('The running backend has not loaded FEFO review yet. Restart the backend, then select Try again.');
 if(!response.ok||!body?.summary||!Array.isArray(body?.cases))throw new ApiError(body?.error||'Historical FEFO evidence is unavailable.');
 return body;
}
export type ChatResult={state:'ready'|'needs_clarification'|'unavailable'|'limit_reached';answer:string;
 structured?:{response_type:string;summary:string;lookup_completed:boolean;coverage:'records_returned'|'partial'|'no_records_checked';explanation_source:'model'|'python';missing_information:string[];
 sections:{kind:string;title:string;evidence_ids:string[];text:string;columns:string[];rows:Record<string,unknown>[]}[]};
 tool_calls:{id:string;name:string;arguments:Record<string,unknown>;status:'ok'|'error';result:unknown}[];
 model_calls:number;provider?:string;model_call_details?:{call:number;requested_model:string|null;returned_model:string|null;status:string;input_tokens?:number;output_tokens?:number;requested_tools?:string[]}[];input_tokens:number;output_tokens:number;warnings:string[]};
export async function askChat(message:string,history:ChatMessage[],signal:AbortSignal,hostedConsent:boolean):Promise<ChatResult>{
 let response:Response;
 try{response=await fetch(`${base}/api/chat`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message,history,hosted_processing_consent:hostedConsent}),signal:AbortSignal.any([signal,AbortSignal.timeout(150000)])});}
 catch(error){if(signal.aborted)throw error;throw new ApiError('Chat could not be reached or timed out. Check the backend and try a narrower question.');}
 const body=await response.json().catch(()=>null);
 if(body?.state==='unavailable'&&typeof body.answer==='string'&&Array.isArray(body.tool_calls))return body;
 if(!response.ok||typeof body?.answer!=='string'||!Array.isArray(body?.tool_calls))throw new ApiError(response.status===422?'This message or conversation is too long. Shorten it or start a new chat.':'Chat is unavailable. The workflow screens remain available.');
 return body;
}
