"""Screening routes must not turn missing documents or partial histories into decisions."""
import pytest
from agent.rules import assess_claim_screening, check
from agent.graph import run_workflow
from agent.schemas import WorkflowRequest


def test_clean_records_are_distinct_from_pending_documents():
    assessment = assess_claim_screening([
        check('invoice_identity', 'pass', 'Matched', '5.3'),
        check('quantity_ceiling', 'pass', 'Within observed supply', '5.5'),
        check('required_evidence', 'needs_review', 'Provide signed documents', '5.3'),
    ])
    assert assessment.record_screening == 'records_passed'
    assert assessment.passed_checks == assessment.record_check_count == 2
    assert assessment.document_readiness == 'awaiting_evidence'
    assert assessment.document_requests == ['Provide signed documents']
    assert assessment.final_decision == 'not_issued'


def test_record_conflicts_take_priority_but_never_issue_rejection():
    assessment = assess_claim_screening([
        check('batch_identity', 'conflict', 'Batch SKU differs', '5.3'),
        check('prior_claim_search', 'needs_review', 'Partial return unclear', '5.6'),
    ])
    assert assessment.record_screening == 'potential_rejection'
    assert assessment.conflict_rule_ids == ['batch_identity']
    assert assessment.review_rule_ids == ['prior_claim_search']
    assert 'Partial return unclear' in assessment.reasons
    assert assessment.document_readiness == 'awaiting_evidence'
    assert assessment.final_decision == 'not_issued'


def test_missing_invoice_gets_human_review_and_specific_document_request():
    assessment = assess_claim_screening([
        check('invoice_identity', 'needs_review', 'Obtain batch ledger and written Area Manager approval.', '5.3'),
        check('required_evidence', 'needs_review', 'Provide signed documents', '5.3'),
    ])
    assert assessment.record_screening == 'human_review'
    assert 'Area Manager approval' in assessment.document_requests[0]
    assert assessment.record_check_count == 1


@pytest.mark.parametrize('checks', [[], [check('required_evidence', 'needs_review', 'Missing documents', '5.3')]])
def test_no_record_checks_cannot_look_like_a_pass(checks):
    assert assess_claim_screening(checks) is None


def test_real_claim_preserves_recorded_status_and_policy_gaps():
    response = run_workflow(WorkflowRequest(mode='claims', input_kind='record', record_id='CLM-2605-04488'))
    assessment = response.claim_assessment
    assert assessment.record_screening == 'human_review'
    assert response.status == 'needs_information'
    assert assessment.record_check_count == len(response.checks) - 1
    assert any('ledger' in d.lower() for d in assessment.document_requests)
    assert any(c.rule_id == 'required_evidence' and c.outcome == 'needs_review' for c in response.checks)
    assert response.evidence['claim_records'][0].values['status'] == 'Credited'
    assert assessment.final_decision == 'not_issued' and response.model_calls == 0


@pytest.mark.parametrize('claim_no,route', [
    ('CLM-2603-01616', 'records_passed'),
    ('CLM-2605-04488', 'human_review'),
    ('CLM-2404-04044', 'potential_rejection'),
])
def test_saved_ui_examples_cover_all_three_screening_routes(claim_no, route):
    response = run_workflow(WorkflowRequest(mode='claims', input_kind='record', record_id=claim_no))
    assert response.claim_assessment.record_screening == route
    assert response.claim_assessment.final_decision == 'not_issued'
    assert response.claim_assessment.document_readiness == 'awaiting_evidence'
    assert any(c.rule_id == 'pts_valuation' and c.calculations for c in response.checks)
