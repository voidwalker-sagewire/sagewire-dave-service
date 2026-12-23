"""Install direct DCC record answers on the active Dave API only.

Immutable source, known-live preflight, backups and rollback. No UI replacement,
patient writes, reference ingestion, clinical-policy changes or model calls.
"""
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import types
import urllib.request

REVISION='70427694be63fafe533dc9eae2923e137a74c0b0'
ROOT=Path('/var/lib/sagewire/record-summaries')
SUPPORT_URL='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/0a20b09a546bce086f8e281a32627c0786994f03/tests/apply_dcc_records.py'
SUPPORT_SHA='52fe016434e6826ad52fa00143a8b8ccabbae1efc5af819dad60ddab21a3de13'
BASE='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/'+REVISION+'/'
# Container path, immutable URL, known previous digest, new digest.
SPECS=[
 ('/app/dave_dcc_records.py',BASE+'dave_dcc_records.py','f599569a8936fa4c03c7e7d081c7ca39f703ef9283fdc1152813ddb041035ba2','ffc7edbd238b58c57f0585bb9b213b39e469afbbe0cd67cbb385a689586375c2'),
 ('/app/herdmate_vet_api.py',BASE+'herdmate_vet_api.py','5b7ba6fbc103458c65c20714b76d4fbd9c13a925be54668830bed2b6acd74bfe','5d277c2f7c1d8a24420e7f5ceb9f38911ae39e8ba5dde0b53b2742fea7424415'),
]


def require_host():
    if os.geteuid()!=0 or socket.gethostname()!='dave-brain-server':
        raise RuntimeError('Use root on the active Dave host only (159.203.129.179)')


def download(url,expected):
    with urllib.request.urlopen(url,timeout=30) as r:data=r.read()
    if hashlib.sha256(data).hexdigest()!=expected:raise RuntimeError('Release checksum mismatch; nothing installed')
    return data


def prepare(s):
    matches=s.for_domain(s.containers(),'dave.sagewire.dev')
    if len(matches)!=1:raise RuntimeError('Expected one labeled Dave API container')
    api=matches[0]
    if not any(m.get('Destination')=='/data' and m.get('RW') for m in api.get('Mounts',[])):
        raise RuntimeError('Expected existing persistent API data volume')
    targets=[]
    for path,url,prior,expected in SPECS:
        before=s.read_file(api['Id'],path)
        if s.digest(before) not in {prior,expected}:raise RuntimeError('Unrecognized live file; nothing changed: '+path)
        after=download(url,expected);compile(after,path,'exec')
        if before!=after:targets.append({'container':api['Id'],'path':path,'mode':'644','before':before,'after':after})
    return api,targets


def summary_check(s,api):
    # Run the real route code with an isolated synthetic snapshot and fail-fast
    # model/search stubs. This process cannot change the running API's globals.
    code='''import ast, asyncio, json, os, types
from pathlib import Path
from typing import Optional
from datetime import datetime
from fastapi import HTTPException, Response
from pydantic import BaseModel, Field
import dave_dcc_records as d

def forbidden(*args,**kwargs):raise AssertionError('Record summary attempted model, RAG or memory access')
a={'LIN':'synthetic-lin','EarTag':'149','UHFNumber':'740086010000353','AnimalType':'Heifer','Status':'Active'}
snapshot={'read_at':'2026-12-23T00:00:00Z','user':{'subject':'synthetic'},'tables':{'animals':[a], 'weights':[{'WeightID':'w','LIN':a['LIN'],'WeightLb':'540','WeighedAt':'12/10/2026','Reason':'Weaning'}], 'treatments':[{'TreatmentID':'t','Animal':a['LIN'],'Product':'Example vaccine','GivenAt':'12/10/2026','Amount':'2','Unit':'cc','Route':'Other','RecordStatus':'Recorded','WithdrawalStatus':'Needs review'}], 'cases':[]}}
d.read_snapshot=lambda *args:snapshot
tree=ast.parse(Path('herdmate_vet_api.py').read_text())
nodes=[n for n in tree.body if isinstance(n,(ast.ClassDef,ast.AsyncFunctionDef)) and n.name in {'VetQuestion','VetAnswer','ask_vet'}]
assert len(nodes)==3
for n in nodes:
 if hasattr(n,'decorator_list'):n.decorator_list=[]
ns={'Optional':Optional,'BaseModel':BaseModel,'Field':Field,'Response':Response,'Header':lambda default:default,'HTTPException':HTTPException,'datetime':datetime,'os':os,'dcc_records':d,'http_requests':None,'search_knowledge':forbidden,'search_memory':forbidden,'save_to_memory':forbidden,'claude':types.SimpleNamespace(messages=types.SimpleNamespace(create=forbidden))}
exec(compile(ast.Module(body=nodes,type_ignores=[]),'synthetic-route','exec'),ns)
for text in ['0353','353','What did calf 0353 receive?','What treatments and weights are recorded for calf 0353?']:
 q=ns['VetQuestion'](question=text,records_mode='dcc21',conversation_history=[{'role':'assistant','content':'Needs review. Solid weaning package. https://unrelated.invalid'}])
 answer=asyncio.run(ns['ask_vet'](q,Response(),'Bearer synthetic'))
 assert answer.confidence=='record_snapshot'
 assert answer.answer.startswith('DCC 2.1 — UHF 0353 • ear tag 149')
 assert '540 lb' in answer.answer and 'Example vaccine; 2 cc; route: Other' in answer.answer
 assert 'Withdrawal period not set:' in answer.answer
 assert 'Needs review' not in answer.answer and 'https://' not in answer.answer and 'weaning package' not in answer.answer
 assert answer.sources==[] and answer.similar_past_cases==[]
assert not d.is_history_question('Calf 0353 is struggling to breathe')
assert not d.is_history_question('0353',has_image=True)
assert not d.is_history_question('What should calf 0353 get?')
print(json.dumps({'short_lookup':'verified','uhf_first':'verified','record_sources':'empty','model_calls':0}))'''
    result=json.loads(s.run(['docker','exec','-w','/app',api['Id'],'python','-c',code]).decode())
    if result.get('short_lookup')!='verified' or result.get('record_sources')!='empty':
        raise RuntimeError('Direct record summary check failed')


def apply(s):
    api,targets=prepare(s)
    before=s.api_get(api,'/vet/status')
    if not before.get('ready') or not before.get('vet_knowledge_docs'):raise RuntimeError('Dave is not healthy before install')
    status,public=s.get_public('/openapi.json')
    if status!=200 or public!=s.api_get(api,'/openapi.json'):raise RuntimeError('Labeled API does not match public API')
    folder=ROOT/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True,mode=0o700)
    receipt={'status':'backed_up','host':socket.gethostname(),'release':REVISION,'backups':str(folder),'reference_docs_before':before['vet_knowledge_docs'],'signed_in_record_check':'pending','model_calls':0,'clinical_baseline_changed':False,'animal_data_changed':False,'targets':s.record_targets(targets,folder)}
    def save():
        p=folder/'receipt.json';p.write_text(json.dumps(receipt,indent=2));p.chmod(0o600)
    save();print('Backups saved. Updating Dave record summaries...',flush=True)
    try:
        for t in targets:
            if s.read_file(t['container'],t['path'])!=t['before']:raise RuntimeError('Concurrent deployment detected')
            s.write_file(t['container'],t['path'],t['after'],t['mode'])
        s.run(['docker','exec',api['Id'],'python','-m','py_compile','/app/dave_dcc_records.py','/app/herdmate_vet_api.py'])
        if targets:s.run(['docker','restart','-t','30',api['Id']],timeout=60)
        s.wait_api(api,before['vet_knowledge_docs'],True)
        summary_check(s,api)
        if s.get_public('/vet/records/status')[0]!=401:raise RuntimeError('Anonymous records access was not denied')
        after=s.api_get(api,'/vet/status')
        if after['vet_knowledge_docs']!=before['vet_knowledge_docs']:raise RuntimeError('Reference count changed')
        receipt.update(status='installed',short_lookup='verified',uhf_first='verified',record_sources='empty',anonymous_record_status=401,reference_docs_after=after['vet_knowledge_docs'])
        save()
    except BaseException:
        print('Verification failed; restoring the prior Dave record-answer code...',flush=True)
        s.restore(targets)
        if targets:
            s.run(['docker','restart','-t','30',api['Id']],timeout=60);s.wait_api(api,before['vet_knowledge_docs'],True)
        receipt['status']='rolled_back';save();raise
    print('BEGIN DAVE RECORD SUMMARY RESULT')
    print(json.dumps({k:v for k,v in receipt.items() if k!='targets'},indent=2))
    print('END DAVE RECORD SUMMARY RESULT')


if __name__=='__main__':
    try:
        require_host();ROOT.mkdir(parents=True,exist_ok=True,mode=0o700)
        support=types.ModuleType('reviewed_records_support')
        exec(compile(download(SUPPORT_URL,SUPPORT_SHA),SUPPORT_URL,'exec'),support.__dict__)
        with (ROOT/'.install.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);apply(support)
    except Exception as e:
        print('RECORD SUMMARY UPDATE STOPPED: '+str(e),flush=True);raise SystemExit(1)
