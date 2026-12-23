"""Start only the isolated clinical release replay; no production deployment."""
import hashlib
import datetime
import fcntl
import json
import os
import socket
import subprocess
import sys
import types
import urllib.request
from pathlib import Path

ENVELOPE_URL='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/f1dccef0c247fdf5adff28fa5c973b5b90b5c282/test-transfer/release-recheck.aesgcm.json'
ENVELOPE_SHA='35158229ad04948645bf91852196a94301456b983851c228917b986633344169'
BUNDLE_SHA='684f7233ba200386a69cdcfc694f529571fc393dd1e6f2d2dcf79a9acb01cfab'
SOURCE_REVISION='a202c0588a1ba36901d2de377381b61b66024ea7'
HELPER_URL='https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/a202c0588a1ba36901d2de377381b61b66024ea7/tests/start_case_test_from_encrypted.py'
HELPER_SHA='7e6e5cff1278d98c14b47681da8f8e427cf9b22c831639f4420a2859b7ba67c1'

def require_host():
    if os.geteuid()!=0 or socket.gethostname()!='dave-brain-server':
        raise ValueError('Run this replay on the active Dave host only (159.203.129.179)')

def download(url,sha):
    with urllib.request.urlopen(url,timeout=30) as r:data=r.read()
    if hashlib.sha256(data).hexdigest()!=sha:raise ValueError('Replay file checksum mismatch; nothing started')
    return data

def docker(args):
    return subprocess.run(['docker',*args],check=True,capture_output=True,text=True,timeout=30).stdout

def selected_api():
    ids=docker(['ps','-q']).split()
    if not ids:raise ValueError('No running Dave API')
    rows=json.loads(docker(['inspect',*ids]))
    rows=[c for c in rows if any('dave.sagewire.dev' in str(v) for v in (c.get('Config',{}).get('Labels') or {}).values())]
    if len(rows)!=1:raise ValueError('Expected one labeled public Dave API')
    return rows[0]

ROOT=Path('/var/lib/sagewire/release-recheck')/SOURCE_REVISION

def start_replay():
    require_host()
    key=os.environ.pop('DAVE_TRANSFER_KEY','')
    if not key:raise ValueError('Private replay transfer key missing')
    row=selected_api()
    current=docker(['exec',row['Id'],'cat','/app/herdmate_vet_api.py']).encode()
    if hashlib.sha256(current).hexdigest() not in {
        '5b7ba6fbc103458c65c20714b76d4fbd9c13a925be54668830bed2b6acd74bfe',
        '5d277c2f7c1d8a24420e7f5ceb9f38911ae39e8ba5dde0b53b2742fea7424415',
    }:
        raise ValueError('Unrecognized live API; no private bundle or replay started')
    helper=types.ModuleType('verified_transfer_support')
    exec(compile(download(HELPER_URL,HELPER_SHA),HELPER_URL,'exec'),helper.__dict__)
    envelope=json.loads(download(ENVELOPE_URL,ENVELOPE_SHA))
    result=subprocess.run(helper.decrypt_command(row['Image']),input=json.dumps({'key':key,'envelope':envelope}).encode(),capture_output=True,timeout=180)
    del key
    if result.returncode:raise ValueError('Private replay bundle could not be authenticated')
    root=helper.unpack(result.stdout,BUNDLE_SHA)
    manifest=json.loads((root/'bundle-manifest.json').read_text())
    if manifest.get('source_revision')!=SOURCE_REVISION:raise ValueError('Replay source revision mismatch')
    receipt={'status':'started','source_revision':SOURCE_REVISION,'started_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'estimated_budget_usd':15.0,'production_changed':False}
    receipt_path=ROOT/'receipt.json';receipt_path.write_text(json.dumps(receipt,indent=2));receipt_path.chmod(0o600)
    print('Verified private bundle. Starting isolated 30-turn recheck; live Dave is unchanged.',flush=True)
    code=subprocess.run([sys.executable,str(root/'start_test.py'),'--production-container',row['Id']],check=False).returncode
    receipt.update(status='completed' if code==0 else 'stopped_needs_review',exit_code=code)
    receipt_path.write_text(json.dumps(receipt,indent=2))
    return code

def main():
    require_host();ROOT.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (ROOT/'.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (ROOT/'receipt.json').exists():
            print('This candidate replay was already started; no second paid run launched.',flush=True)
            print('Receipt: '+str(ROOT/'receipt.json'),flush=True)
            return 0
        return start_replay()

if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        print('RELEASE REPLAY STOPPED: '+type(error).__name__+': '+str(error),flush=True)
        raise SystemExit(1)
