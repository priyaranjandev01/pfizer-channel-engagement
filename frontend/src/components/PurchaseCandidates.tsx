import { useEffect, useState } from 'react';
import type { PurchaseCandidate, PurchaseCandidatesResult } from '../lib/api';
import { Badge, Source, type Evidence } from './ui';

export default function PurchaseCandidates({ result, disabled, onChoose, onOpen }: {
  result: PurchaseCandidatesResult; disabled: boolean;
  onChoose: (candidate: PurchaseCandidate) => void; onOpen: (e: Evidence) => void;
}) {
  const [confirmed, setConfirmed] = useState<number | null>(null);
  useEffect(() => setConfirmed(null), [result]);
  return <div className="purchase-candidates"><div className="panel-top"><h3>Possible purchase matches</h3><Badge>{result.total_candidates} candidate(s)</Badge></div>
    <p>Product: <strong>{result.query.product_text}</strong> · Purchase month: <strong>{result.query.purchase_month}</strong></p>
    <p className="small muted">{result.message}</p>
    {result.stockist_candidates.length > 1 && <p className="inline-message">The sender name matches multiple stockists. Check the code and city on each invoice.</p>}
    {!result.candidates.length && <p>No matching purchases were found with these hints in the supplied records. Confirm the stockist code, product and purchase month, or obtain the invoice.</p>}
    {result.candidates.map(candidate => { const v = candidate.invoice.values;
      const stockist = result.stockist_candidates.find(s => s.values.stockist_code === v.stockist_code)?.values;
      return <div className="claim-candidate" key={candidate.invoice.source_row}>
        <strong>{v.invoice_no} · {v.invoice_date}</strong>
        <p>{stockist?.stockist_name || v.stockist_code} · {stockist?.city || ''} ({v.stockist_code})</p>
        <p>{candidate.product.values.product_description} · {v.sku_code} · Pack: {candidate.product.values.pack}</p>
        <p>Batch: <strong>{v.batch_no}</strong> · Master expiry: {candidate.batch_records.length === 1 ? candidate.batch_records[0].values.expiry_date : 'Needs reconciliation'}</p>
        <p>Recorded supply: {v.invoiced_qty} paid + {v.free_qty} free packs. This is not the return quantity.</p>
        <Source label={`${candidate.invoice.source_file} · row ${candidate.invoice.source_row}`} content={candidate} onOpen={onOpen}/>
        {candidate.can_use_in_draft ? <><label className="confirmation-check"><input type="checkbox" checked={confirmed === candidate.invoice.source_row} disabled={disabled} onChange={e => setConfirmed(e.target.checked ? candidate.invoice.source_row : null)}/>I verified this stockist/invoice and confirmed this batch on the returned goods or a verified return record.</label>
          <button className="secondary-button" disabled={disabled || confirmed !== candidate.invoice.source_row} onClick={() => { onChoose(candidate); setConfirmed(null); }}>Use confirmed match in draft</button></> : <p className="inline-message">This row has ambiguous batch or repeat evidence. Reconcile it before entering a reference.</p>}
      </div>;
    })}
    {result.omitted_candidates > 0 && <p className="small muted">Showing 50 of {result.total_candidates} candidates. Narrow the stockist or product hints to review the rest.</p>}
    {result.excluded_repeat_rows > 0 && <p className="small muted">{result.excluded_repeat_rows} excluded repeat row(s) are not offered as separate candidates.</p>}
  </div>;
}
