"""Product review controller plus the retained legacy batch-question demo.

Email extraction returns quoted candidates for human review. Confirmed forms and
existing claim IDs use deterministic evidence/rules; no node authorizes credit.
"""
from typing import Annotated, TypedDict
from uuid import uuid4

from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from agent.llm import get_llm
from agent.tools import TOOLS
from agent.schemas import ClaimForm, ClaimSearch, WorkflowRequest, WorkflowResponse
from agent.evidence import get_evidence_store
from agent.rules import assess_claim_screening, review_claim
from agent.extraction import ExtractionReport, extract_email
from agent.claim_tools import enrich_email_report, get_batch_intelligence, get_stock_allocation, review_scheme

MAX_TRIPS = 4
SYSTEM = (
    "You answer questions about Pfizer Limited's General Medicines trade channel for an internal user. "
    "Use the tools for every fact. If a tool returns found=false, say so. Never invent a batch, date or number."
)


class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    trips: int


def call_model(state: State) -> dict:
    llm = get_llm().bind_tools(TOOLS)
    reply = llm.invoke([SystemMessage(SYSTEM), *state["messages"]])
    return {"messages": [reply], "trips": state.get("trips", 0) + 1}


def run_tools(state: State) -> dict:
    by_name = {t.name: t for t in TOOLS}
    out = []
    for call in state["messages"][-1].tool_calls:
        result = by_name[call["name"]].invoke(call["args"])
        out.append(ToolMessage(content=str(result), tool_call_id=call["id"], name=call["name"]))
    return {"messages": out}


def route(state: State) -> str:
    last = state["messages"][-1]
    if getattr(last, "tool_calls", None) and state["trips"] < MAX_TRIPS:
        return "tools"
    return END


builder = StateGraph(State)
builder.add_node("model", call_model)
builder.add_node("tools", run_tools)
builder.add_edge(START, "model")
builder.add_conditional_edges("model", route, {"tools": "tools", END: END})
builder.add_edge("tools", "model")
graph = builder.compile()


def run_question(question: str) -> dict:
    final = graph.invoke({"messages": [HumanMessage(question)], "trips": 0})
    evidence = [m.content for m in final["messages"] if isinstance(m, ToolMessage)]
    return {"answer": final["messages"][-1].content, "evidence": evidence, "model_calls": final["trips"]}


# Product workflow controller. The tool-loop above remains the legacy demo.
# Existing claims receive deterministic screens; Finance retains credit authority.
class WorkflowState(TypedDict, total=False):
    request_id: str
    request: WorkflowRequest
    executed_nodes: list[str]
    response: WorkflowResponse
    evidence_result: dict
    checks: list
    email_extraction: ExtractionReport


def accept_request(state: WorkflowState) -> dict:
    return {"executed_nodes": ["accept_request"]}


def select_workflow(state: WorkflowState) -> str:
    if state["request"].mode == "schemes" and state["request"].input_kind == "form":
        return "scheme_review"
    if state["request"].mode == "stock" and state["request"].input_kind == "form":
        return "stock_review"
    if state["request"].mode == "claims" and state["request"].input_kind == "email":
        return "email"
    return state["request"].mode


def extract_claim_email(state: WorkflowState) -> dict:
    return {"email_extraction": extract_email(state["request"].email_text),
            "executed_nodes": [*state["executed_nodes"], "extract_email"]}


def lookup_email_references(state: WorkflowState) -> dict:
    return {"email_extraction": enrich_email_report(state["email_extraction"], state["request"].sender_name),
            "executed_nodes": [*state["executed_nodes"], "lookup_email_references"]}


def retrieve_claim_evidence(state: WorkflowState) -> dict:
    result = {}
    if state["request"].input_kind == "record":
        result["evidence_result"] = get_evidence_store().claim_evidence(state["request"].record_id)
    elif state["request"].input_kind == "form":
        result["evidence_result"] = get_evidence_store().form_evidence(ClaimForm.model_validate(state["request"].fields))
    elif state["request"].input_kind == "claim_search":
        result["evidence_result"] = get_evidence_store().search_claims(ClaimSearch.model_validate(state["request"].fields))
    return {**result, "executed_nodes": [*state["executed_nodes"], "retrieve_claim_evidence"]}


def stock_pending(state: WorkflowState) -> dict:
    return {"executed_nodes": [*state["executed_nodes"], "stock_pending"]}


def review_stock(state: WorkflowState) -> dict:
    return {"evidence_result":get_stock_allocation.invoke(state["request"].fields),
            "executed_nodes":[*state["executed_nodes"],"review_stock"]}


def retrieve_batch_evidence(state: WorkflowState) -> dict:
    return {"evidence_result": get_batch_intelligence.invoke({"batch_no": state["request"].record_id}),
            "executed_nodes": [*state["executed_nodes"], "retrieve_batch_evidence"]}


def screen_claim(state: WorkflowState) -> dict:
    result = state.get("evidence_result", {})
    checks = review_claim(result["evidence"], result.get("submitted_claim")) if result.get("status") == "evidence_retrieved" else []
    return {"checks": checks, "executed_nodes": [*state["executed_nodes"], "screen_claim"]}


def schemes_pending(state: WorkflowState) -> dict:
    return {"executed_nodes": [*state["executed_nodes"], "schemes_pending"]}


def screen_scheme(state: WorkflowState) -> dict:
    result = review_scheme.invoke(state["request"].fields)
    return {"evidence_result":result,"checks":result["checks"],
            "executed_nodes":[*state["executed_nodes"],"review_scheme"]}


def format_pending_response(state: WorkflowState) -> dict:
    mode = state["request"].mode
    nodes = [*state["executed_nodes"], "format_response"]
    owner = {"claims": "Finance", "stock": "Supply Chain", "schemes": "Sales / Finance", "batch": "Supply Chain"}[mode]
    evidence_result = state.get("evidence_result", {})
    status = evidence_result.get("status", "not_implemented")
    checks = state.get("checks", [])
    assessment = assess_claim_screening(checks) if mode == "claims" else None
    if checks and mode == "claims":
        status = "potential_conflict" if any(c.outcome == "conflict" for c in checks) else "needs_information"
    extraction = state.get("email_extraction")
    if extraction:
        status = {"ready": "extraction_ready", "invalid": "extraction_invalid", "unavailable": "extraction_unavailable"}[extraction.state]
    messages = {
        "evidence_retrieved": "Claim evidence retrieved from static extracts. Policy checks and approval are not implemented yet.",
        "record_not_found": "Claim not found in the supplied extract. No policy decision was made.",
        "needs_information": "Claim screens require additional evidence or clarification before Finance review." if checks else "Claim reference is ambiguous in the supplied extract. Review the source rows before proceeding.",
        "potential_conflict": "Record screens found potential conflicts. Reconcile the evidence and stated assumptions before a Finance decision; no credit is approved or rejected.",
        "not_implemented": f"The {mode} route is selected. This input's evidence retrieval and policy checks are not implemented yet.",
        "extraction_ready": "Email fields extracted and source quotations validated. Review each line before audit; extraction is not verification or approval.",
        "extraction_invalid": "Email extraction could not be validated. Use manual entry; no policy audit has run.",
        "extraction_unavailable": "Hosted email extraction is unavailable. Manual forms and existing-record reviews still work.",
        "claim_search_complete": evidence_result.get("message", "Claim history search completed."),
        "batch_found": "Batch master and available supply/claim history retrieved from validated records.",
        "batch_needs_review": "Batch history found, but the master identity needs reconciliation. Inspect source records before relying on a product or expiry.",
        "batch_not_found": "Batch not found in the supplied master, sales or claims records. Check the exact identifier or request archived evidence.",
        "stock_review_ready": "Stock snapshot screened. Cover and CDC suggestions are provisional scenarios requiring Supply Chain review; no movement is authorized.",
        "stock_snapshot_not_found": "No inventory snapshot exists for the selected date. Choose an available observation date.",
        "scheme_review_ready": "Registered scheme terms and observed purchases checked. Resolve flagged terms and evidence before Sales / Finance approval; no free goods are authorized.",
    }
    return {
        "executed_nodes": nodes,
        "response": WorkflowResponse(
            request_id=state["request_id"], mode=mode, status=status,
            message=messages[status],
            next_owner=owner, executed_nodes=nodes,
            evidence=evidence_result.get("evidence", {}),
            data_snapshot=evidence_result.get("data_snapshot", {}),
            warnings=[w for w in evidence_result.get("warnings", []) if not checks or w != "No policy checks or credit approval have been performed."] + (["Python record screens have run. Documentary verification and final approval remain with the responsible owners."] if checks else []),
            checks=checks,
            claim_assessment=assessment,
            submitted_claim=evidence_result.get("submitted_claim"),
            email_extraction=extraction,
            model_calls=extraction.model_calls if extraction else 0,
            claim_search=evidence_result.get("claim_search"),
            batch_summary=evidence_result.get("batch_summary"),
            stock_review=evidence_result.get("stock_review"),
            scheme_review=evidence_result.get("scheme_review"),
        ),
    }


workflow_builder = StateGraph(WorkflowState)
workflow_builder.add_node("accept_request", accept_request)
workflow_builder.add_node("retrieve_claim_evidence", retrieve_claim_evidence)
workflow_builder.add_node("screen_claim", screen_claim)
workflow_builder.add_node("extract_email", extract_claim_email)
workflow_builder.add_node("lookup_email_references", lookup_email_references)
workflow_builder.add_node("stock_pending", stock_pending)
workflow_builder.add_node("review_stock", review_stock)
workflow_builder.add_node("retrieve_batch_evidence", retrieve_batch_evidence)
workflow_builder.add_node("schemes_pending", schemes_pending)
workflow_builder.add_node("review_scheme", screen_scheme)
workflow_builder.add_node("format_response", format_pending_response)
workflow_builder.add_edge(START, "accept_request")
workflow_builder.add_conditional_edges("accept_request", select_workflow, {
    "claims": "retrieve_claim_evidence", "email": "extract_email", "stock": "stock_pending", "stock_review":"review_stock", "schemes": "schemes_pending", "scheme_review":"review_scheme", "batch": "retrieve_batch_evidence",
})
workflow_builder.add_edge("retrieve_claim_evidence", "screen_claim")
workflow_builder.add_edge("extract_email", "lookup_email_references")
workflow_builder.add_edge("lookup_email_references", "format_response")
workflow_builder.add_edge("retrieve_batch_evidence", "format_response")
workflow_builder.add_edge("review_stock", "format_response")
workflow_builder.add_edge("review_scheme", "format_response")
for branch in ("screen_claim", "stock_pending", "schemes_pending"):
    workflow_builder.add_edge(branch, "format_response")
workflow_builder.add_edge("format_response", END)
workflow_graph = workflow_builder.compile()


def run_workflow(request: WorkflowRequest) -> WorkflowResponse:
    """Run an isolated request; only email extraction uses the hosted model."""
    final = workflow_graph.invoke({"request_id": str(uuid4()), "request": request})
    return final["response"]
