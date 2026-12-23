"""Install only the normal-history renderer on the active Dave API.

No UI replacement, reference ingestion, patient writes, or model calls.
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

REVISION='54ff608caed47456617313fe7a41d2e7c3175adc'
MODULE_SHA='5d2e8d32cd989f61af52e2e0bbf342b42287305834f432c3a8de9172f657ac9f'
PRIOR_MODULE_SHA='1cffaef151e405de447ae4c039ca4ac6eb1acc27d4aa67cba61d50e57964fe88'
API_SHA='5b7ba6fbc103458c65c20714b76d4fbd9c13a925be54668830bed2b6acd74bfe'
SUPPORT_URL='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/0a20b09a546bce086f8e281a32627c0786994f03/tests/apply_dcc_records.py'
SUPPORT_SHA='52fe016434e6826ad52fa00143a8b8ccabbae1efc5af819dad60ddab21a3de13'
MODULE_URL='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/'+REVISION+'/dave_dcc_records.py'


def download(url, expected):
    with urllib.request.urlopen(url,timeout=30) as r:data=r.read()
    if hashlib.sha256(data).hexdigest()!=expected:raise RuntimeError('Release checksum mismatch; nothing installed')
    return data


def prepare(s):
    matches=s.for_domain(s.containers(),'dave.sagewire.dev')
    if len(matches)!=1:raise RuntimeError('Expected one labeled Dave API container')
    api=matches[0]
    if not any(m.get('Destination')=='/data' and m.get('RW') for m in api.get('Mounts',[])):
        raise RuntimeError('Expected existing persistent API data volume')
    if s.digest(s.read_file(api['Id'],'/app/herdmate_vet_api.py'))!=API_SHA:
        raise RuntimeError('Unrecognized API controller; nothing changed')
    path='/app/dave_dcc_records.py';before=s.read_file(api['Id'],path)
    if s.digest(before) not in {PRIOR_MODULE_SHA,MODULE_SHA}:
        raise RuntimeError('Unrecognized history module; nothing changed')
    after=download(MODULE_URL,MODULE_SHA);compile(after,path,'exec')
    return api,([] if before==after else [{'container':api['Id'],'path':path,'mode':'644','before':before,'after':after}])


def renderer_check(s,api):
    # Synthetic history only. Imports no model client and reads no workbook.
    code='''import dave_dcc_records as d, json
base={"GivenAt":"12/10/2026","Product":"Example vaccine","Amount":"2","Unit":"cc","Route":"Subcutaneous","WithdrawalStatus":"Needs review","MeatHoldUntil":"12/31/2026","LotNumber":"","InstructionsSource":""}
record={"animal":{"EarTag":"example","AnimalType":"Heifer"},"read_at":"2026-12-21T00:00:00Z","weights":[],"treatments":[base],"counts":{"weights":0,"treatments":1},"omitted":{"weights":0,"treatments":0,"cases":0}}
text=d.history_answer(record)
assert "Needs review" not in text and "unconfirmed" not in text
assert "meat withdrawal ends: 12/31/2026" in text
assert d.withdrawal_information(base)["missing"]==[]
base["MeatHoldUntil"]=""
assert d.withdrawal_information(base)["missing"]==["withdrawal period not set"]
assert "Withdrawal period not set" in d.history_answer(record)
print(json.dumps({"ordinary_history":"verified","missing_withdrawal_input":"verified","model_calls":0}))'''
    result=json.loads(s.run(['docker','exec',api['Id'],'python','-c',code]).decode())
    if result.get('ordinary_history')!='verified':raise RuntimeError('History renderer check failed')


def apply(s):
    api,targets=prepare(s)
    before=s.api_get(api,'/vet/status')
    if not before.get('ready') or not before.get('vet_knowledge_docs'):raise RuntimeError('Dave is not healthy before install')
    status,public=s.get_public('/openapi.json')
    if status!=200 or public!=s.api_get(api,'/openapi.json'):raise RuntimeError('Labeled API does not match public API')
    folder=Path('/var/lib/sagewire/ordinary-history')/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True,mode=0o700)
    receipt={'status':'backed_up','host':socket.gethostname(),'release':REVISION,'backups':str(folder),'reference_docs_before':before['vet_knowledge_docs'],'signed_in_record_check':'pending','model_calls':0,'clinical_baseline_changed':False,'appsheet_version':'1.000364','targets':s.record_targets(targets,folder)}
    def save():
        p=folder/'receipt.json';p.write_text(json.dumps(receipt,indent=2));p.chmod(0o600)
    save();print('Backups saved. Updating Dave treatment-history wording...',flush=True)
    try:
        for t in targets:
            if s.read_file(t['container'],t['path'])!=t['before']:raise RuntimeError('Concurrent deployment detected')
            s.write_file(t['container'],t['path'],t['after'],t['mode'])
        s.run(['docker','exec',api['Id'],'python','-m','py_compile','/app/dave_dcc_records.py'])
        if targets:s.run(['docker','restart','-t','30',api['Id']],timeout=60)
        s.wait_api(api,before['vet_knowledge_docs'],True)
        renderer_check(s,api)
        if s.get_public('/vet/records/status')[0]!=401:raise RuntimeError('Anonymous records access was not denied')
        after=s.api_get(api,'/vet/status')
        if after['vet_knowledge_docs']!=before['vet_knowledge_docs']:raise RuntimeError('Reference count changed')
        receipt.update(status='installed',history_renderer='verified',anonymous_record_status=401,reference_docs_after=after['vet_knowledge_docs'])
        save()
    except BaseException:
        print('Verification failed; restoring the prior history module...',flush=True)
        s.restore(targets)
        if targets:
            s.run(['docker','restart','-t','30',api['Id']],timeout=60);s.wait_api(api,before['vet_knowledge_docs'],True)
        receipt['status']='rolled_back';save();raise
    print('BEGIN DCC NORMAL HISTORY RESULT')
    print(json.dumps({k:v for k,v in receipt.items() if k!='targets'},indent=2))
    print('END DCC NORMAL HISTORY RESULT')


if __name__=='__main__':
    try:
        if os.geteuid()!=0 or socket.gethostname()!='dave-brain-server':raise RuntimeError('Use root on the active Dave host only')
        root=Path('/var/lib/sagewire/ordinary-history');root.mkdir(parents=True,exist_ok=True,mode=0o700)
        support=types.ModuleType('reviewed_records_support')
        exec(compile(download(SUPPORT_URL,SUPPORT_SHA),SUPPORT_URL,'exec'),support.__dict__)
        with (root/'.install.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);apply(support)
    except Exception as e:
        print('NORMAL HISTORY UPDATE STOPPED: '+str(e),flush=True);raise SystemExit(1)
