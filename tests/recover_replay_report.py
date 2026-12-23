"""Recover existing accepted answers from private evidence files; never call a model."""
import argparse
from collections import OrderedDict
import importlib.util
import json
from pathlib import Path

BROKEN_REVISION = '1809839d5a72261e5a46aec4eb2d61620fd34e4f'


def recover(output):
    output = Path(output).resolve()
    info = json.loads((output / 'run-info.json').read_text())
    if (info.get('source_revision') != BROKEN_REVISION
            or info.get('suite', {}).get('selection') != 'fixed-replies'):
        raise ValueError('Not the affected pinned fixed-replies run')
    code = output.parent / 'code'
    suite = json.loads((code / 'suite.json').read_text())
    groups = OrderedDict()
    for path in sorted(output.glob('evidence-*.json')):
        trace = json.loads(path.read_text())
        session = trace.get('session_id')
        if session == 'format-preflight':
            continue
        if not isinstance(session, str) or not session:
            raise ValueError('Missing session identifier')
        if trace.get('policy_revision') != 'field-evidence-14':
            raise ValueError('Evidence policy mismatch')
        if not isinstance(trace.get('answer'), str) or not trace['answer'].strip():
            raise ValueError('Missing saved answer')
        groups.setdefault(session, []).append(trace)
    if len(groups) != len(suite['cases']):
        raise ValueError('Missing or extra evidence sessions; refusing to invent replies')
    rows, used = [], set()
    for session, traces in groups.items():
        matches = [case for case in suite['cases'] if
                   [t['question'] for t in case['turns']] == [t.get('question') for t in traces]]
        if len(matches) != 1 or matches[0]['id'] in used:
            raise ValueError('Evidence does not uniquely match complete case wording/order')
        case = matches[0]
        used.add(case['id'])
        for index, trace in enumerate(traces, 1):
            data = {'answer': trace['answer'], 'sources': trace['sources'],
                    'reply_origin': trace['reply_path'], 'model_attempts': trace['model_attempts'],
                    'known_failure_flags': trace['known_failure_flags'],
                    'conversation_policy_revision': trace['policy_revision']}
            row = dict(case=case['id'], turn=index, session_id=session,
                       question=trace['question'], status='manual_review_required',
                       revised_response=data, review_criteria=case['review_criteria'],
                       screening_flags=['guard:' + f for f in data['known_failure_flags']],
                       recovered_from_evidence=True)
            if index == 1 and case.get('initial_history'):
                row['initial_history'] = case['initial_history']
            rows.append(row)
    expected = info['suite'].get('turns')
    if len(rows) != expected:
        raise ValueError('Saved answer count differs from selected turn count')
    # Import only local, standard-library report helpers; no service/provider startup.
    def module(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        result = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(result)
        return result
    replay = module('recovered_field_replay', code / 'field_case_replay.py')
    for row in rows:
        row['screening_flags'] = replay.screen(row['revised_response']['answer'], case_id=row['case']) + row['screening_flags']
    summary = replay.summarize(rows)
    summary.update(planned_turns=expected, unattempted_turns=0, replay_complete=True)
    report = dict(kind='answer_review_packet', policy_revision='field-evidence-14',
                  summary=summary, run_info=info, turns=rows,
                  limitations=[
                      'Recovered from saved accepted-answer evidence after final report assembly failed; no new model calls.',
                      'Full original HTTP payloads and response timing were not preserved by this run.',
                      'Text-only engineering review; clinical review not performed.',
                      'Supplied passages remain in the original evidence files on the server.'])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    report = recover(args.output)
    # Never replace the old diagnostics or pretend a new live replay occurred.
    path = Path(args.output) / 'recovered-results.json'
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print('BEGIN DAVE JSON REPORT')
    print(json.dumps(report, ensure_ascii=False, separators=(',', ':')))
    print('END DAVE JSON REPORT')


if __name__ == '__main__':
    main()
