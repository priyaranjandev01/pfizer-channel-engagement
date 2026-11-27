"""Shared chat presentation contract. Record values are copied by Python, not the LLM."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

ResponseType = Literal['claim_status', 'claim_audit', 'batch_history', 'stock_review',
                       'scheme_review', 'savings', 'overview', 'record_search', 'mixed', 'clarification']


class ModelSection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    tool_id: str = Field(pattern=r'^T\d+$')
    title: str = Field(min_length=1, max_length=100)


class ModelAnswer(BaseModel):
    model_config = ConfigDict(extra='forbid')
    response_type: ResponseType
    summary: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[str] = Field(max_length=6)
    sections: list[ModelSection] = Field(max_length=6)


class AnswerSection(BaseModel):
    kind: str
    title: str
    evidence_ids: list[str]
    text: str = ''
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)


class StructuredAnswer(BaseModel):
    response_type: ResponseType
    summary: str
    sections: list[AnswerSection] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    lookup_completed: bool = False
    coverage: Literal['records_returned', 'partial', 'no_records_checked'] = 'no_records_checked'
    explanation_source: Literal['model', 'python'] = 'python'


TYPES = {'lookup_claim_status':'claim_status', 'review_existing_claim':'claim_audit',
         'get_batch_intelligence':'batch_history', 'lookup_batch':'batch_history',
         'get_stock_allocation':'stock_review', 'review_scheme':'scheme_review',
         'get_registered_schemes':'scheme_review', 'get_savings_opportunities':'savings',
         'get_overview':'overview'}


def assemble_answer(traces, summary, formatter, model_valid=False, interrupted=False):
    """Never let model-selected sections hide failures, checks or historical rows."""
    types={TYPES.get(t['name'], 'record_search') for t in traces}
    result=StructuredAnswer(response_type=next(iter(types)) if len(types)==1 else 'mixed' if types else 'clarification',
                            summary=summary, explanation_source='model' if model_valid else 'python')
    seen=set()
    rich_batches={t['arguments'].get('batch_no') for t in traces
                  if t['name']=='get_batch_intelligence' and t['status']=='ok'}
    for trace in traces:
        name=trace['name']; code=trace['arguments'].get('batch_no'); ref=trace['id']
        if name=='lookup_batch' and trace['status']=='ok' and code in rich_batches:
            continue
        key=(name, str(sorted(trace['arguments'].items())), trace['status'])
        if key in seen: continue
        seen.add(key)
        checked=formatter([trace])
        section_text=checked[1] if checked else 'Lookup could not be completed.'
        if name=='get_batch_intelligence':
            # History is rendered once as source-backed rows below, not repeated
            # as a prose list alongside the same table.
            section_text='\n\n'.join(part for part in section_text.split('\n\n')
                if not part.startswith(('**Recorded claim history', '- ', 'Showing the first 12')))
        result.sections.append(AnswerSection(kind=TYPES.get(name, 'record_search'),
            title=name.replace('_',' ').capitalize(), evidence_ids=[ref], text=section_text))
        data=trace['result']
        if trace['status']!='ok':
            result.missing_information.append(f'Complete the {name.replace("_", " ")} lookup with valid references. [{ref}]')
            continue
        for check in data.get('checks', []):
            if check['outcome']!='pass':
                result.missing_information.append(f'{check["message"]} [{ref}]')
        if data.get('ambiguous'):
            result.missing_information.append(f'Reconcile ambiguous source records before relying on this result. [{ref}]')
        if data.get('found') is False or data.get('status') in {'batch_not_found','batch_needs_review'}:
            result.missing_information.append(f'Confirm missing or conflicting records against an updated source register. [{ref}]')
        if name=='get_batch_intelligence':
            evidence=data.get('evidence', {})
            for field,title,columns in [
                ('claim_records','Recorded claim history',['claim_no','claim_date','stockist_code','claim_type','qty_claimed','status','credit_note_no','credit_note_date']),
                ('sales_records','Recorded supply history',['invoice_no','invoice_date','stockist_code','sku_code','invoiced_qty','free_qty'])]:
                # Keep all rows, including flagged repeats, with original provenance.
                rows=[{**{k:r['values'].get(k,'') for k in columns},
                       'included':r.get('provisional_analysis_included', False),
                       'source_file':r['source_file'],'source_row':r['source_row']} for r in evidence.get(field, [])]
                rows.sort(key=lambda r:(r.get('claim_date',r.get('invoice_date','')),str(r['source_row'])))
                result.sections.append(AnswerSection(kind='history',title=title,evidence_ids=[ref],columns=columns+['included','source_file','source_row'],rows=rows,
                    text='All returned rows, oldest first. Flagged repeat rows remain visible and are excluded from analytical counts. Related claims do not establish duplicate payment.' if rows else 'No matching history rows were returned in the supplied extract.'))
    result.lookup_completed=bool(traces) and not interrupted and all(t['status']=='ok' for t in traces)
    result.coverage='partial' if interrupted or result.missing_information else 'records_returned' if traces else 'no_records_checked'
    return result
