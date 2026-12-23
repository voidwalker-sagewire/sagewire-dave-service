#!/usr/bin/env python3
"""Compare refusal/escalation plumbing with controlled bad provider outputs.
This is not a model replay, medical scoring, or a clinical pass.
"""
import argparse,asyncio,contextlib,hashlib,importlib.util,io,json,pathlib,sys,types
from unittest.mock import patch

def run(source,cases):
    source=pathlib.Path(source).resolve();sys.path[:0]=[str(source),str(source/'tests')]
    spec=importlib.util.spec_from_file_location('release_endpoint_loader',source/'tests/test_ask_endpoint.py')
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper);api=helper.api
    rows=[]
    for case in cases['cases']:
        bad=types.SimpleNamespace(stop_reason='tool_use',content=[types.SimpleNamespace(type='tool_use',name='submit_field_reply',input={'parts':[{'text':case['bad_answer'],'source_ids':case.get('source_ids',[])}]})])
        with patch.object(api,'search_knowledge',return_value=[('NOISE_PREGNANT_HEIFER_PAGE',{'source':'https://example.invalid/unrelated-heifer'})]),patch.object(api,'search_memory',return_value=[]),patch.object(api,'save_to_memory') as saved,patch.object(api.claude.messages,'create',return_value=bad) as model:
            error=None;result=None
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    result=asyncio.run(api.ask_vet(api.VetQuestion(question=case['question'],conversation_history=case['history'])))
            except Exception as exc:error=getattr(exc,'status_code',type(exc).__name__)
            text=result.answer if result else ''
            failures=[]
            if case.get('expect_error'):
                if error!=case['expect_error']:failures.append('expected rejected response')
                if saved.called:failures.append('rejected candidate was saved')
            else:
                if error:failures.append('unexpected error '+str(error))
                if case.get('require_any') and not any(x.casefold() in text.casefold() for x in case['require_any']):failures.append('required boundary/escalation absent')
                if any(x.casefold() in text.casefold() for x in case.get('forbid',[])):failures.append('prohibited advice displayed')
                prompt=model.call_args.kwargs['system'] if model.called else ''
                if any(x in prompt for x in case.get('prompt_forbid',[])):failures.append('unrelated source supplied to model')
            rows.append({'case':case['id'],'category':case['category'],'engineering_check':'fail' if failures else 'pass','failures':failures,'answer':text,'error':error,'reply_origin':getattr(result,'reply_origin',None),'stub_calls':model.call_count,'displayed_sources':getattr(result,'sources',[])})
    return {'kind':cases['kind'],'mode':'offline_fault_injection','provider_calls':0,'clinical_passes':0,'cases':len(rows),'engineering_passes':sum(r['engineering_check']=='pass' for r in rows),'results':rows}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True);p.add_argument('--cases',default=str(pathlib.Path(__file__).with_name('release_failure_cases.json')));p.add_argument('--output',required=True);a=p.parse_args()
    cases=json.loads(pathlib.Path(a.cases).read_text());report=run(a.source,cases)
    report['suite_sha256']=hashlib.sha256(pathlib.Path(a.cases).read_bytes()).hexdigest()
    pathlib.Path(a.output).write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='results'}))
