"""Inject a known report error, then let the live local model correct it."""
import argparse
import copy
import json
import time
from pathlib import Path

from report_guard import call_model, get_evidence, review


def run_probe(record, corrective_call=call_model):
    evidence = get_evidence(record)
    original_cpa = evidence['current_kpis']['cpa_usd']
    if original_cpa is None:
        raise ValueError('Select an investigation with a defined current CPA.')

    # Use a structurally valid synthetic report, not a fabricated model response.
    bad = copy.deepcopy({key: value for key, value in evidence.items()
                         if key != 'recorded_changes'})
    bad.update({
        'causation_status': 'unproven',
        'hypotheses': ['The recorded changes may explain the reported issue.'],
        'next_steps': ['Verify measurement periods before drawing causal conclusions.'],
    })
    bad['current_kpis']['cpa_usd'] = original_cpa + 5.0
    calls = 0

    def injected_first_call(messages):
        nonlocal calls
        calls += 1
        if calls == 1:
            return json.dumps(bad, allow_nan=False)
        return corrective_call(messages)

    audit = review(record, model_call=injected_first_call)
    attempts = audit['attempts']
    first_errors = attempts[0]['errors'] if attempts else []
    detected = any('current_kpis.cpa_usd:' in error for error in first_errors)
    corrected = (
        detected and audit['validation_passed'] and audit['reflection_used']
        and len(attempts) == 2 and calls == 2
        and audit.get('report', {}).get('current_kpis', {}).get('cpa_usd') == original_cpa
    )
    audit['probe'] = {
        'first_response_synthetic': True,
        'expected_cpa': original_cpa,
        'injected_cpa': bad['current_kpis']['cpa_usd'],
        'error_detected': detected,
        'correction_passed': bool(corrected),
        'corrective_callback_calls': max(0, calls - 1),
    }
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact', type=Path)
    args = parser.parse_args()
    record = json.loads(args.artifact.read_text(encoding='utf-8-sig'))
    audit = run_probe(record)
    audit['source_artifact'] = args.artifact.name
    output = args.artifact.with_name(f'reflection_probe_{time.time_ns()}.json')
    output.write_text(json.dumps(audit, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps({
        **audit['probe'],
        'validation_passed': audit['validation_passed'],
        'reflection_used': audit['reflection_used'],
        'attempts': len(audit['attempts']),
        'first_attempt_errors': audit['attempts'][0]['errors'] if audit['attempts'] else [],
        'final_route': audit['route'],
        'latency_seconds': audit['latency_seconds'],
    }, indent=2))
    print(f'Evidence saved to {output}')
    return 0 if audit['probe']['correction_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
