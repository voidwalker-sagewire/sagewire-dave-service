"""Install UHF-first lookup and matching identity labels on the active Dave host.

Only the records module and its two static UI files change; no patient writes or model calls.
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

REVISION='087ec3603c2b55471d6bc737b69b954e35bad632'
MODULE_SHA='f599569a8936fa4c03c7e7d081c7ca39f703ef9283fdc1152813ddb041035ba2'
PRIOR_MODULE_SHA='5d2e8d32cd989f61af52e2e0bbf342b42287305834f432c3a8de9172f657ac9f'
API_SHA='5b7ba6fbc103458c65c20714b76d4fbd9c13a925be54668830bed2b6acd74bfe'
SUPPORT_URL='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/0a20b09a546bce086f8e281a32627c0786994f03/tests/apply_dcc_records.py'
SUPPORT_SHA='52fe016434e6826ad52fa00143a8b8ccabbae1efc5af819dad60ddab21a3de13'
MODULE_URL='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/'+REVISION+'/dave_dcc_records.py'


def download(url, expected):
    with urllib.request.urlopen(url,timeout=30) as r:data=r.read()
    if hashlib.sha256(data).hexdigest()!=expected:raise RuntimeError('Release checksum mismatch; nothing installed')
    return data


def specs():
    base='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/'+REVISION+'/'
    return [
        ('api','/app/dave_dcc_records.py',MODULE_URL,PRIOR_MODULE_SHA,MODULE_SHA),
        ('web','/usr/share/nginx/html/dcc-records.js',base+'web/dcc-records.js','38d63298d0ccba9c20e0fa86223d3814ef79a2a578695cd94fc0663a321139a9','68a9ed4a6bc720d4a0a3ea909f5f9f0f882e105dc13851dd13ab442f637cfd42'),
        ('web','/usr/share/nginx/html/dcc-vet.html',base+'web/dcc-vet.html','ca4a7d69ca23e48e9e2f3d2c8b027a95809b2eb8ee7d879b5bbe9743c4813684','f4acaa86586a12461736703e0c47f4ad1957f27e4070effaacc9388cfc8c4485'),
    ]


def prepare(s):
    items=s.containers()
    apis=s.for_domain(items,'dave.sagewire.dev');webs=s.for_domain(items,'scanner.herdmate.ag')
    if len(apis)!=1 or len(webs)!=1:raise RuntimeError('Expected one labeled Dave API and one Scanner container')
    api,web=apis[0],webs[0]
    if not any(m.get('Destination')=='/data' and m.get('RW') for m in api.get('Mounts',[])):
        raise RuntimeError('Expected existing persistent API data volume')
    if s.digest(s.read_file(api['Id'],'/app/herdmate_vet_api.py'))!=API_SHA:
        raise RuntimeError('Unrecognized API controller; nothing changed')
    targets=[]
    for kind,path,url,prior,expected in specs():
        cid=api['Id'] if kind=='api' else web['Id']
        before=s.read_file(cid,path)
        if s.digest(before) not in {prior,expected}:raise RuntimeError('Unrecognized live file; nothing changed: '+path)
        after=download(url,expected)
        if path.endswith('.py'):compile(after,path,'exec')
        if before!=after:targets.append({'container':cid,'path':path,'mode':'644','before':before,'after':after})
    return api,web,targets


def asset_check():
    for kind,path,url,prior,expected in specs():
        if kind!='web':continue
        name=path.rsplit('/',1)[-1]
        req=urllib.request.Request('https://scanner.herdmate.ag/'+name+'?uhf_release='+REVISION,headers={'Cache-Control':'no-cache'})
        with urllib.request.urlopen(req,timeout=30) as r:
            if hashlib.sha256(r.read()).hexdigest()!=expected:raise RuntimeError('Public asset mismatch: '+name)
            if name=='dcc-vet.html' and 'no-store' not in r.headers.get('Cache-Control',''):
                raise RuntimeError('Records entry no-store policy missing')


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


def lookup_check(s,api):
    # Independent synthetic patients. No source workbook, model client or writes.
    code='''import dave_dcc_records as d, json
animals=[{'LIN':'a','EarTag':'149','UHFNumber':'740086010000149'}, {'LIN':'b','EarTag':'149','UHFNumber':'740086010000353'}, {'LIN':'c','EarTag':'83'}]
s={'tables':{'animals':animals}}
assert d.choose(s,'tag 149')['animal']['LIN']=='a'
assert d.choose(s,'tag 0353')['animal']['LIN']=='b'
assert d.choose(s,'tag 353')['animal']['LIN']=='b'
assert d.choose(s,'tag 0149',selected_lin='b')['animal']['LIN']=='a'
assert d.choose(s,'tag 83')['animal']['LIN']=='c'
assert d.choose(s,'ear tag 149')['status']=='clarification_required'
animals[2]['UHFNumber']='740086010000353'
assert d.choose(s,'tag 0353')['status']=='clarification_required'
assert d.choose(s,'UHF 740086010000353')['status']=='clarification_required'
assert d.animal_label(animals[1])=='UHF 0353 • ear tag 149'
print(json.dumps({'uhf_first_lookup':'verified','duplicate_guard':'verified','model_calls':0}))'''
    result=json.loads(s.run(['docker','exec',api['Id'],'python','-c',code]).decode())
    if result.get('uhf_first_lookup')!='verified' or result.get('duplicate_guard')!='verified':raise RuntimeError('UHF lookup check failed')


def apply(s):
    api,web,targets=prepare(s)
    before=s.api_get(api,'/vet/status')
    if not before.get('ready') or not before.get('vet_knowledge_docs'):raise RuntimeError('Dave is not healthy before install')
    status,public=s.get_public('/openapi.json')
    if status!=200 or public!=s.api_get(api,'/openapi.json'):raise RuntimeError('Labeled API does not match public API')
    folder=Path('/var/lib/sagewire/uhf-lookup')/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True,mode=0o700)
    receipt={'status':'backed_up','host':socket.gethostname(),'release':REVISION,'backups':str(folder),'reference_docs_before':before['vet_knowledge_docs'],'signed_in_record_check':'pending','model_calls':0,'clinical_baseline_changed':False,'animal_data_changed':False,'targets':s.record_targets(targets,folder)}
    def save():
        p=folder/'receipt.json';p.write_text(json.dumps(receipt,indent=2));p.chmod(0o600)
    save();print('Backups saved. Updating Dave UHF-first lookup...',flush=True)
    api_changed=any(t['container']==api['Id'] for t in targets)
    try:
        for t in targets:
            if s.read_file(t['container'],t['path'])!=t['before']:raise RuntimeError('Concurrent deployment detected')
            s.write_file(t['container'],t['path'],t['after'],t['mode'])
        s.run(['docker','exec',api['Id'],'python','-m','py_compile','/app/dave_dcc_records.py'])
        if api_changed:s.run(['docker','restart','-t','30',api['Id']],timeout=60)
        s.wait_api(api,before['vet_knowledge_docs'],True)
        renderer_check(s,api)
        lookup_check(s,api)
        asset_check()
        if s.get_public('/vet/records/status')[0]!=401:raise RuntimeError('Anonymous records access was not denied')
        after=s.api_get(api,'/vet/status')
        if after['vet_knowledge_docs']!=before['vet_knowledge_docs']:raise RuntimeError('Reference count changed')
        receipt.update(status='installed',history_renderer='verified',uhf_first_lookup='verified',public_assets='verified',anonymous_record_status=401,reference_docs_after=after['vet_knowledge_docs'])
        save()
    except BaseException:
        print('Verification failed; restoring the prior lookup and labels...',flush=True)
        s.restore(targets)
        if api_changed:
            s.run(['docker','restart','-t','30',api['Id']],timeout=60);s.wait_api(api,before['vet_knowledge_docs'],True)
        receipt['status']='rolled_back';save();raise
    print('BEGIN DCC UHF LOOKUP RESULT')
    print(json.dumps({k:v for k,v in receipt.items() if k!='targets'},indent=2))
    print('END DCC UHF LOOKUP RESULT')


if __name__=='__main__':
    try:
        if os.geteuid()!=0 or socket.gethostname()!='dave-brain-server':raise RuntimeError('Use root on the active Dave host only')
        root=Path('/var/lib/sagewire/uhf-lookup');root.mkdir(parents=True,exist_ok=True,mode=0o700)
        support=types.ModuleType('reviewed_records_support')
        exec(compile(download(SUPPORT_URL,SUPPORT_SHA),SUPPORT_URL,'exec'),support.__dict__)
        with (root/'.install.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);apply(support)
    except Exception as e:
        print('UHF LOOKUP UPDATE STOPPED: '+str(e),flush=True);raise SystemExit(1)
