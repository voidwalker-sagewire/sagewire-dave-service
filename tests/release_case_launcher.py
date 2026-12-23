#!/usr/bin/env python3
"""Run one pinned, isolated Opus release recheck; never deploy clinical code."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import server_case_launcher as base

FROZEN_BASELINE='1809839d5a72261e5a46aec4eb2d61620fd34e4f'
MODEL='claude-opus-5-5'
PROFILE='opus-5.5-medium-8192-json-schema-v2'
KNOWN_LIVE_API={
 '5b7ba6fbc103458c65c20714b76d4fbd9c13a925be54668830bed2b6acd74bfe',
 '5d277c2f7c1d8a24420e7f5ceb9f38911ae39e8ba5dde0b53b2742fea7424415',
}


def inspect_live(container):
    rows=json.loads(base.docker(['inspect',container]))
    if len(rows)!=1 or not rows[0].get('State',{}).get('Running'):
        raise ValueError('Expected one running Dave API')
    row=rows[0]
    if not any('dave.sagewire.dev' in str(v) for v in (row['Config'].get('Labels') or {}).values()):
        raise ValueError('Selected container is not the public Dave API')
    digest=hashlib.sha256(base.docker(['exec',container,'cat','/app/herdmate_vet_api.py']).encode()).hexdigest()
    if digest not in KNOWN_LIVE_API:raise ValueError('Unrecognized live API; no test or deployment started')
    return row,digest


def launch(root,container):
    manifest=base.verify_bundle(root)
    if manifest.get('frozen_answer_baseline_revision')!=FROZEN_BASELINE:
        raise ValueError('Frozen baseline mismatch')
    suite=json.loads((root/'suite.json').read_text())
    if len(suite.get('cases',[]))!=8 or sum(len(c['turns']) for c in suite['cases'])!=30:
        raise ValueError('Expected the fixed eight-case, thirty-turn selection')
    row,digest=inspect_live(container)
    original_env,original_revision=base.model_environment,base.EXPECTED_PRODUCTION_REVISION
    def selected_environment(values):
        env=original_env(values)
        env.update(CLAUDE_MODEL=MODEL,DAVE_REPLAY_MODEL_PROFILE=PROFILE,DAVE_REPLAY_DIAGNOSTICS_DIR='/replay-output')
        return env
    try:
        base.model_environment=selected_environment
        # The installed source digest and public label were verified above.
        # Use its exact installed image ID; never pull or rebuild production.
        base.EXPECTED_PRODUCTION_REVISION=row['Config']['Image'].rsplit(':',1)[-1]
        print('Isolated Opus replay only; $15 estimated-token cap, no model fallback.',flush=True)
        result=base.launch(root,container,1)
    finally:
        base.model_environment=original_env;base.EXPECTED_PRODUCTION_REVISION=original_revision
    output=Path(result['output'])
    info=json.loads((output/'run-info.json').read_text())
    info.update(source_revision=manifest['source_revision'],frozen_answer_baseline_revision=FROZEN_BASELINE,
                live_api_sha256=digest,model=MODEL,model_profile=PROFILE,
                suite={'selection':'reconstructed-fixed-replies','sha256':hashlib.sha256((root/'suite.json').read_bytes()).hexdigest(),'cases':8,'turns':30},
                clinical_review='pending')
    (output/'run-info.json').write_text(json.dumps(info,indent=2))
    subprocess.run(['docker','logs','--follow','--tail','12',result['container']],check=False)
    report=output/'revised-results.json'
    if not report.is_file():
        print('Replay did not finish. Private diagnostics: '+str(output),flush=True)
        return 1
    data=json.loads(report.read_text())
    print('BEGIN DAVE RELEASE RECHECK RESULT')
    print(json.dumps({'kind':'release_recheck_result','container':result['container'],'output':str(output),'source_revision':manifest['source_revision'],'frozen_answer_baseline_revision':FROZEN_BASELINE,'summary':data['summary'],'model_usage':data.get('run_info',{}).get('model_usage'),'clinical_review':'not_performed'},indent=2))
    print('END DAVE RELEASE RECHECK RESULT')
    # All exact supplied passages and replies remain in the private full report.
    compact={'kind':'answer_review_packet','policy_revision':data.get('policy_revision'),'summary':data['summary'],'run_info':data.get('run_info'),'limitations':data.get('limitations',[])+['Full exact passage catalog remains in the private revised-results.json; no clinical pass awarded.'],'turns':[{k:v for k,v in t.items() if k in {'case','turn','question','status','screening_flags','review_criteria','revised_response','error'}} for t in data['turns']]}
    print('BEGIN DAVE JSON REPORT');print(json.dumps(compact,ensure_ascii=False));print('END DAVE JSON REPORT')
    return 0 if data['summary'].get('replay_complete') else 1

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--production-container',required=True);args=parser.parse_args()
    try:raise SystemExit(launch(Path(__file__).resolve().parent,args.production_container))
    except Exception as error:
        print('RELEASE REPLAY STOPPED: '+type(error).__name__+': '+str(error),flush=True);raise SystemExit(1)
