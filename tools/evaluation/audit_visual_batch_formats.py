"""Diagnose archived visual response formats without calling a model.

Input is the sanitized evidence bundle collected from batch proofs and events.
Historical scientific results are never rewritten or reclassified.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path


def classify(event, ids):
    text = "\n".join(part.get("text", "") for item in event.get("output", [])
                     if item.get("type") == "message" for part in item.get("content", [])
                     if part.get("type") == "output_text").strip()
    normalized = text
    fenced = text.startswith("```") and text.endswith("```") and "\n" in text
    if fenced:
        normalized = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    result = None
    try:
        result = json.loads(normalized)
        parsed = True
    except ValueError:
        parsed = False
    rows = result.get("frames") if isinstance(result, dict) else None
    actual_ids = ([row.get("frame_id") if isinstance(row, dict) else None for row in rows]
                  if isinstance(rows, list) else None)
    usage = event.get("usage") or {}
    return dict(response_id=event.get("response_id"),batch_id=event.get("batch_id"),
                frame_ids=ids,status=event.get("status"),
                incomplete_details=event.get("incomplete_details"),usage=usage,
                output_tokens=usage.get("output_tokens"),
                reasoning_tokens=(usage.get("output_tokens_details") or {}).get("reasoning_tokens"),
                explicit_output_limit=(event.get("status") == "max_tokens" or
                    (event.get("incomplete_details") or {}).get("reason") == "max_output_tokens"),
                markdown_fence_present="```" in text,wrapped_entirely_in_fence=fenced,
                json_parseable=parsed,top_level_keys=list(result) if isinstance(result,dict) else None,
                frames_array_present=isinstance(rows,list),actual_frame_ids=actual_ids,
                frame_ids_match=actual_ids==ids,
                task_review_in_reader_output="observation_review" in text,
                text=text)


def analyze(evidence):
    cases=[]
    for cell in evidence['cells']:
        errors={a['response_id']:a for batch in cell['batches']
                for a in batch['data'].get('attempt_records',[])
                if a.get('status')=='invalid_format' and a.get('response_id')}
        responses=[x for x in cell['responses'] if x.get('phase')=='visual_batch']
        batch_ids={x['batch_id'] for x in responses}
        # Match response IDs, not task names: later runs have the same task/batch names.
        assert all(any(x.get('response_id') in
                       {a.get('response_id') for a in batch['data'].get('attempt_records',[])}
                       for batch in cell['batches']) for x in responses)
        analyzed=[dict(classify(x,x['frame_ids']),format_error=errors.get(x['response_id']))
                  for x in responses]
        failed_ids={b['data']['batch_id'] for b in cell['batches'] if b['data']['status']=='failed'}
        terminal=[x for x in analyzed if x['batch_id'] in failed_ids]
        cases.append(dict(task=cell['baseline']['cell']['task'],cell_id=cell['baseline']['cell']['cell_id'],
                          reason=cell['baseline']['reason'],visual_batches=len(batch_ids),
                          failed_batch_ids=sorted(failed_ids),terminal_failed_batch_responses=terminal,
                          earlier_format_errors=[x for x in analyzed if x['format_error'] and x['batch_id'] not in failed_ids],
                          decision_terminal_response=next((x for x in reversed(cell['responses'])
                              if x.get('phase')!='visual_batch'),None)))
    terminal=[x for c in cases for x in c['terminal_failed_batch_responses']]
    return dict(schema='visual-format-audit-v1',cases=cases,
        summary=dict(invalid_cells=len(cases),reader_format_failure_cells=sum(bool(c['failed_batch_ids']) for c in cases),
            other_invalid_cells=sum(not c['failed_batch_ids'] for c in cases),
            terminal_failed_batch_responses=len(terminal),
            terminal_statuses=dict(Counter(x['status'] for x in terminal)),
            explicit_output_limit_responses=sum(x['explicit_output_limit'] for x in terminal),
            output_tokens_range=[min(x['output_tokens'] for x in terminal),max(x['output_tokens'] for x in terminal)],
            reasoning_tokens_range=[min(x['reasoning_tokens'] for x in terminal),max(x['reasoning_tokens'] for x in terminal)],
            invalid_json_responses=sum(not x['json_parseable'] for x in terminal),
            parseable_wrong_envelope_responses=sum(x['json_parseable'] and not x['frames_array_present'] for x in terminal),
            frame_id_mismatch_with_frames_array=sum(x['frames_array_present'] and not x['frame_ids_match'] for x in terminal),
            task_review_in_reader_output=sum(x['task_review_in_reader_output'] for x in terminal),
            markdown_fence_present=sum(x['markdown_fence_present'] for x in terminal)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=analyze(json.loads(args.evidence.read_bytes()))
    with args.output.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print(json.dumps(result['summary']))


if __name__=='__main__':main()
