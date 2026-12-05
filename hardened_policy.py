"""Restricted operational advisory for the static synthetic AegisOps database.

Model prose is retained in the audit only, never released as operational advice.
Re-reading the current database checks source consistency, not historical authenticity.
No action authorization, tenant authentication, or write tools are implemented.
"""
import argparse
import json
import time
from pathlib import Path

from database import get_campaign_metrics, get_recent_changes
from policy_pipeline import run_policy_pipeline
from resilient_policy import resolve, verified_context, select_rules

ROOT = Path(__file__).resolve().parent


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=True)


def verify_source(audit, metrics_fn=get_campaign_metrics, changes_fn=get_recent_changes):
    """Compare every successful tool result with an independent read of the demo DB."""
    campaign = audit['campaign_id']
    metrics = metrics_fn(campaign)
    if not isinstance(metrics, dict) or 'error' in metrics or metrics.get('campaign_id') != campaign:
        raise ValueError('Current source metrics unavailable')
    changes = changes_fn(campaign)
    if not isinstance(changes, list) or any(row.get('campaign_id') != campaign for row in changes):
        raise ValueError('Current source events unavailable or out of scope')
    expected = {'lookup_metrics': metrics, 'lookup_changes': changes}
    seen = set()
    for entry in audit['base_pipeline']['investigation']['tool_trace']:
        name = entry['tool']
        if name not in expected or entry.get('arguments'):
            raise ValueError('Unexpected tool or arguments')
        # Failed tool requests are not accepted as evidence in the hardened release path.
        if canonical(entry['result']) != canonical(expected[name]):
            raise ValueError(f'Source evidence mismatch: {name}')
        seen.add(name)
    if seen != set(expected):
        raise ValueError('Required source evidence missing')
    return True


def harden(audit, *, metrics_fn=get_campaign_metrics, changes_fn=get_recent_changes):
    start = time.perf_counter()
    result = {'campaign_id': audit.get('campaign_id'), 'status': 'failed',
              'route': 'HUMAN_REVIEW', 'source_verified': False,
              'advisory_source': 'none', 'model_prose_released': False,
              'advisory': None, 'original_audit': audit}
    try:
        prior = resolve(audit)
        result['original_policy_status'] = prior.get('original_policy_status')
        result['prior_resolution_status'] = prior['status']
        result['prior_advisory_source'] = prior['advisory_source']
        if prior['status'] not in ('completed', 'fallback_advisory'):
            raise ValueError(prior.get('error', 'Upstream resolution failed'))
        base, evidence, passages = verified_context(audit)
        verify_source(audit, metrics_fn, changes_fn)
        result['source_verified'] = True
        rules, recommendations = select_rules(base, evidence, passages)
        if not rules:
            raise ValueError('No approved operational advisory for this evidence')
        # Do not attempt to classify arbitrary model prose as safe with keyword checks.
        result.update(status='restricted_advisory', advisory_source='approved_rules',
                      rule_ids=rules, advisory={'status': 'advisory', 'recommendations': recommendations})
    except Exception as exc:
        result['error'] = f'{type(exc).__name__}: {exc}'
    result['resolution_seconds'] = round(time.perf_counter() - start, 6)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path)
    parser.add_argument('--campaign')
    parser.add_argument('--ticket')
    args = parser.parse_args()
    if args.artifact:
        if args.campaign is not None or args.ticket is not None:
            parser.error('Choose artifact replay or campaign and ticket, not both')
        audit = json.loads(args.artifact.read_text(encoding='utf-8-sig'))
        result = harden(audit)
        result['source_artifact'] = args.artifact.name
        result['execution_mode'] = 'artifact_replay'
    else:
        if args.campaign is None or args.ticket is None:
            parser.error('Provide --campaign and --ticket, or --artifact')
        start = time.perf_counter()
        result = harden(run_policy_pipeline(args.campaign, args.ticket))
        result['execution_mode'] = 'live_pipeline'
        result['total_latency_seconds'] = round(time.perf_counter() - start, 3)
    path = ROOT / f'hardened_policy_{time.time_ns()}.json'
    path.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k != 'original_audit'}, indent=2))
    print(f'Evidence saved to {path}')
    return int(result['status'] == 'failed')


if __name__ == '__main__':
    raise SystemExit(main())
