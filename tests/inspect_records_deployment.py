"""Read-only deployment inventory. Never prints environment or credentials.

Run on the host serving dave.sagewire.dev and scanner.herdmate.ag. This does
not restart a service, read cattle data, make model calls, or change files.
"""
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import urllib.request


def command(args):
    try:
        p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
        return p.stdout if p.returncode==0 else b""
    except (OSError,subprocess.TimeoutExpired):
        return b""


def digest(data):
    return hashlib.sha256(data).hexdigest() if data else None


def inspect():
    report={"kind":"dcc_records_deployment_inspection", "read_only":True, "host":socket.gethostname(), "containers":[], "systemd":[]}
    ids=command(["docker","ps","--format","{{.ID}}|||{{.Names}}"])
    for line in ids.decode().splitlines():
        cid,name=line.split('|||',1)
        raw=command(["docker","inspect",cid])
        if not raw:continue
        info=json.loads(raw)[0];labels=info.get('Config',{}).get('Labels') or {}
        domains=[domain for domain in ('dave.sagewire.dev','scanner.herdmate.ag') if any(domain in str(v) for v in labels.values())]
        if not domains and not any(part in name.lower() for part in ('herdmate-dave','sagewire-dave')):continue
        item={"id":cid,"name":name,"domains":domains,"image_id":info.get('Image'),"workdir":info.get('Config',{}).get('WorkingDir'),"files":[],
              "mounts":[{"source":m.get('Source'),"destination":m.get('Destination'),"rw":m.get('RW')} for m in info.get('Mounts',[])]}
        paths=['/app/herdmate_vet_api.py','/usr/share/nginx/html/vet.html','/app/vet.html','/var/www/html/vet.html']
        cwd=item['workdir']
        if cwd and cwd.startswith('/'):
            paths.extend([cwd.rstrip('/')+'/herdmate_vet_api.py',cwd.rstrip('/')+'/vet.html'])
        for path in dict.fromkeys(paths):
            data=command(['docker','exec',cid,'cat',path])
            if data:item['files'].append({"path":path,"sha256":digest(data)})
        report['containers'].append(item)
    for unit in ['herdmate-dave.service','herdmate-vet.service']:
        pid=command(['systemctl','show',unit,'--property=MainPID','--value']).decode().strip()
        if not pid or pid=='0':continue
        item={'unit':unit,'pid':pid}
        try:
            cwd=os.readlink('/proc/'+pid+'/cwd');item['cwd']=cwd
            file=Path(cwd)/'herdmate_vet_api.py'
            if file.is_file():item['api_sha256']=digest(file.read_bytes())
        except OSError:pass
        report['systemd'].append(item)
    report['public']={}
    for name,url in [('api','https://dave.sagewire.dev/openapi.json'),('page','https://scanner.herdmate.ag/vet.html')]:
        try:
            with urllib.request.urlopen(url,timeout=20) as r:data=r.read()
            report['public'][name]={'sha256':digest(data)}
            if name=='api':report['public'][name]['paths']=list(json.loads(data).get('paths',{}))
        except Exception as e:report['public'][name]={'error':type(e).__name__}
    return report


if __name__=='__main__':
    print('BEGIN DCC RECORDS DEPLOYMENT CHECK')
    print(json.dumps(inspect(),indent=2))
    print('END DCC RECORDS DEPLOYMENT CHECK')
