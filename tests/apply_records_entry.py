"""Install the records entry/cache/response fix on the active Dave host only.

The paired payloads are immutable. Use existing reviewed maintenance helpers;
never invoke their original installer. No patient writes or model requests.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import types
import urllib.request
import datetime

API_REV = '1a4403a667966922b6d7fa62880d976e9462992c'
UI_REV = 'c92dcce0ed389847965ae024e9269a7856418dab'
SUPPORT_URL = 'https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/0a20b09a546bce086f8e281a32627c0786994f03/tests/apply_dcc_records.py'
SUPPORT_SHA = '52fe016434e6826ad52fa00143a8b8ccabbae1efc5af819dad60ddab21a3de13'
API_BASE = 'https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/'+API_REV+'/'
UI_BASE = 'https://raw.githubusercontent.com/voidwalker-sagewire/uhf_ear_tag_app/'+UI_REV+'/'
# kind, container path, download URL, prior hashes (None = absent), release hash
SPECS = [
 ('web','/usr/share/nginx/html/dcc-vet.html',UI_BASE+'dcc-vet.html',{None},'773b1d461f0fac8349fe206af0fccb892fc88ae559006cd59ab45115fb89dbbc'),
 ('web','/usr/share/nginx/html/dcc-records.js',UI_BASE+'dcc-records.js',{'34b22bea226c4aff55fa35a51e32a2c4dfc05688c19a2915c0d2acaf39a2c477'},'34b22bea226c4aff55fa35a51e32a2c4dfc05688c19a2915c0d2acaf39a2c477'),
 ('web','/usr/share/nginx/html/index.html',UI_BASE+'index.html',{'66a0ee15259cfa0d0b5b1685471ec60c8223e3953e47089cfca6e1c60d2b0b7a'},'2f7b174ddfe7165714c40cbabab99c927b2e938b9b1a055722e5e94c12a77ff2'),
 ('web','/usr/share/nginx/html/gateway.html',UI_BASE+'gateway.html',{'f57d3a77021812481c26cd738062190f0e8820bf010ed911e492d0acb3d0556a'},'62ece8e88c5853f2e809f16f7e75adfbeed91b80ff1b3a8a42195b0f71181afa'),
 ('web','/etc/nginx/conf.d/dcc-records-cache.conf',UI_BASE+'nginx-dcc-cache.conf',{None},'ac49d6f0741fbff03b669d19f85772b9a5103911b7331d341a75c4764b6f1cb1'),
 ('api','/app/dave_dcc_records.py',API_BASE+'dave_dcc_records.py',{'04d7015617db0a61dbbab5a232b2f1035034ccfb3e7fdb263a0ec1010254e794'},'1cffaef151e405de447ae4c039ca4ac6eb1acc27d4aa67cba61d50e57964fe88'),
 ('api','/app/herdmate_vet_api.py',API_BASE+'herdmate_vet_api.py',{'ff480a72af97a0561d0c2bf36ea69357368d05410569031870a3b6be4fd6e0b9'},'5b7ba6fbc103458c65c20714b76d4fbd9c13a925be54668830bed2b6acd74bfe')
]


def download(url, expected):
    with urllib.request.urlopen(url,timeout=30) as r: data=r.read()
    if hashlib.sha256(data).hexdigest()!=expected: raise RuntimeError('Release checksum mismatch; no install')
    return data


def prepare(s, items):
    api=s.for_domain(items,'dave.sagewire.dev');web=s.for_domain(items,'scanner.herdmate.ag')
    if len(api)!=1 or len(web)!=1: raise RuntimeError('Expected one labeled API and one Scanner on the active host')
    api,web=api[0],web[0]
    if not any(m.get('Destination')=='/data' and m.get('RW') for m in api.get('Mounts',[])):
        raise RuntimeError('Existing persistent API data volume was not found')
    targets=[]
    for kind,path,url,allowed,expected in SPECS:
        cid=api['Id'] if kind=='api' else web['Id']
        before=s.read_file(cid,path)
        if s.digest(before) not in allowed|{expected}: raise RuntimeError('Unrecognized live file; no install: '+path)
        after=download(url,expected)
        if path.endswith('.py'): compile(after,path,'exec')
        if before!=after: targets.append({'container':cid,'path':path,'mode':'644','before':before,'after':after})
    return targets,api,web


def apply(s):
    targets,api,web=prepare(s,s.containers())
    before=s.api_get(api,'/vet/status')
    if not before.get('ready') or not before.get('vet_knowledge_docs'): raise RuntimeError('Dave is not healthy before install')
    status,public=s.get_public('/openapi.json')
    if status!=200 or public!=s.api_get(api,'/openapi.json'): raise RuntimeError('The labeled API does not match the public API')
    folder=Path('/var/lib/sagewire/records-entry')/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True,mode=0o700)
    receipt={'status':'backed_up','host':socket.gethostname(),'api_release':API_REV,'ui_release':UI_REV,
             'backups':str(folder),'reference_docs_before':before['vet_knowledge_docs'],'signed_in_record_check':'pending','model_calls':0,
             'targets':s.record_targets(targets,folder)}
    def save():
        p=folder/'receipt.json';p.write_text(json.dumps(receipt,indent=2));p.chmod(0o600)
    save();print('Backups saved. Installing records entry and cache policy...',flush=True)
    api_changed=any(t['container']==api['Id'] for t in targets)
    try:
        for t in targets: s.write_file(t['container'],t['path'],t['after'],t['mode'])
        s.run(['docker','exec',web['Id'],'nginx','-t'])
        s.run(['docker','exec',web['Id'],'nginx','-s','reload'])
        s.run(['docker','exec',api['Id'],'python','-m','py_compile','/app/herdmate_vet_api.py','/app/dave_dcc_records.py'])
        if api_changed: s.run(['docker','restart','-t','30',api['Id']],timeout=60)
        s.wait_api(api,before['vet_knowledge_docs'],True)
        status,health=s.get_public('/vet/records/health')
        if status!=200 or health.get('build')!='records-3' or not health.get('history_question_guard'):
            raise RuntimeError('The public records build did not match')
        if s.get_public('/vet/records/status')[0]!=401: raise RuntimeError('Anonymous records access was not denied')
        # Known records-only request: the compiled/tested new branch returns
        # before RAG, field memory or any provider call.
        status,reply=s.get_public('/vet/ask',{'question':'What treatments and weights are recorded for calf 149?'})
        if status!=200 or reply.get('records_status',{}).get('status')!='connection_required' or reply.get('sources') or reply.get('similar_past_cases'):
            raise RuntimeError('The disconnected page did not return the connection guard')
        req=urllib.request.Request('https://scanner.herdmate.ag/dcc-vet.html?records_build=3',headers={'Cache-Control':'no-cache'})
        with urllib.request.urlopen(req,timeout=20) as r:
            html=r.read();cache=r.headers.get('Cache-Control','')
        if hashlib.sha256(html).hexdigest()!=SPECS[0][4]: raise RuntimeError('Public entry page did not match')
        if 'no-store' not in cache: raise RuntimeError('Public records page did not send the no-store cache policy')
        receipt.update(status='installed',public_entry='https://scanner.herdmate.ag/dcc-vet.html',cache_control=cache,
                       disconnected_history_guard='verified',anonymous_record_status=401,reference_docs_after=s.api_get(api,'/vet/status')['vet_knowledge_docs'])
        save()
    except BaseException:
        print('Verification failed; restoring this host...',flush=True)
        s.restore(targets)
        s.run(['docker','exec',web['Id'],'nginx','-t']);s.run(['docker','exec',web['Id'],'nginx','-s','reload'])
        if api_changed:
            s.run(['docker','restart','-t','30',api['Id']],timeout=60);s.wait_api(api,before['vet_knowledge_docs'],False)
        receipt['status']='rolled_back';save();raise
    print('BEGIN DCC RECORDS ENTRY RESULT')
    print(json.dumps({k:v for k,v in receipt.items() if k!='targets'},indent=2))
    print('END DCC RECORDS ENTRY RESULT')


if __name__=='__main__':
    try:
        if os.geteuid()!=0 or socket.gethostname()!='dave-brain-server': raise RuntimeError('Use root on the inspected active Dave host only')
        root=Path('/var/lib/sagewire/records-entry');root.mkdir(parents=True,exist_ok=True,mode=0o700)
        support=types.ModuleType('reviewed_records_support')
        exec(compile(download(SUPPORT_URL,SUPPORT_SHA),SUPPORT_URL,'exec'),support.__dict__)
        with (root/'.install.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);apply(support)
    except Exception as e:
        print('RECORDS ENTRY STOPPED: '+str(e),flush=True)
        raise SystemExit(1)
