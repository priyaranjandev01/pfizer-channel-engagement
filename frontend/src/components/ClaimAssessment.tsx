import type { ReviewResult } from '../lib/api';
import { Badge } from './ui';

const outcomes = {
  records_passed: { stamp: 'Checks passed', label: 'Record screening passed', tone: 'success' },
  potential_rejection: { stamp: 'Potential rejection', label: 'Record conflicts found', tone: 'danger' },
  human_review: { stamp: 'Human review', label: 'Record evidence needs review', tone: 'warning' },
} as const;
const currency = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 });

export default function ClaimAssessment({ result }: { result: ReviewResult }) {
  const assessment = result.claim_assessment;
  if (!assessment) return <p className="muted">{result.message}</p>;
  const outcome = outcomes[assessment.record_screening];
  const value = result.checks.find(c => c.rule_id === 'pts_valuation')?.calculations.reconstructed_claim_value_inr;
  return <div className="claim-assessment">
    <div className={`claim-screening-card ${assessment.record_screening}`} role="status">
      <div className="screening-card-top"><div><span className="screening-eyebrow">Automated record screening</span><strong className="screening-stamp">{outcome.stamp}</strong></div>
        <div className="screening-value"><span>CLAIM VALUE AT MASTER PTS</span><strong>{value == null ? 'Not established' : currency.format(Number(value))}</strong></div>
      </div>
      <div className="screening-caption"><Badge tone={outcome.tone}>{outcome.label}</Badge><span>{assessment.passed_checks} of {assessment.record_check_count} record checks passed</span></div>
      <ul className="screening-reasons">{assessment.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
      <p className="screening-next"><strong>Next:</strong> {assessment.next_action}</p>
      <p className="screening-limit">Screening recommendation. Final claim approval or rejection has not been issued.</p>
    </div>
    <details className="screening-documents"><summary><strong>Documents and approval</strong><Badge tone="warning">Awaiting evidence</Badge></summary>
      <p>Document readiness is separate from the record checks above. Provide claim-linked evidence for verification.</p>
      <ul>{assessment.document_requests.map(request => <li key={request}>{request}</li>)}</ul>
      <p>Next owner: {result.next_owner}. The recorded register status does not verify these documents.</p>
    </details>
  </div>;
}
