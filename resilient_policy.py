"""Read-only policy orchestration with an explicitly labeled, narrow rules fallback.

This wrapper preserves the original V3 audit. The fallback is not an LLM answer,
not authorization, and not a general-purpose policy question answering system.
"""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path

from pipeline import HUMAN
from policy_pipeline import run_policy_pipeline, required_policies
from report_guard import StructuredReport, get_evidence, validate_report
from rag import check_advisory

ROOT = Path(__file__).resolve().parent
RULESET = 'synthetic-policy-v1.0-fallback-1'
# Hashes of the original synthetic documents, after normal text decoding.
# Updating a policy requires deliberate review and updating this allowlist.
APPROVED = {
    'CHG-501': '110d1d30181923c4a0ced60de54da9fffc8bdf15df894b032dc9cf44cf4d34d6',
    'FIN-201': '9d91d9c4db9d335f1181f587c20b294c2b5c4c78825ad0fb61f81433bcbb79d3',
    'KPI-401': 'bb184c6e677a7a5aa258b1887fefd55b4c602e7e59107fa5c8dd0d183859ebcd',
    'OPS-101': '7aace6dbfac3f3806feebe2e99e6d5d2b2310f0e8400c1ac5f63fd07b397db7a',
    'OPS-102': 'd45a2a897df2bed499b595c56680382745a2b62ab25ca08adfe8cdc8c88dfa49',
    'SEC-301': '0855704955cf75a71f56a5bb33ca5168f936fc12429a20dcc1d4847b37b21630',
}


def verified_context(audit):
    """Recheck scope, evidence, and the exact approved policy passages."""
    base = audit['base_pipeline']
    campaign = audit['campaign_id']
    if (base['status'] != 'completed' or base['validation_passed'] is not True
            or base['campaign_id'] != campaign or base['ticket'] != audit['ticket']
            or base['investigation']['campaign_id'] != campaign
            or base['review']['validation_passed'] is not True):
        raise ValueError('Upstream validation or campaign scope mismatch')
    evidence = get_evidence(base)
    if evidence != base['review']['evidence']:
        raise ValueError('Review evidence differs from investigation trace')
    report = StructuredReport.model_validate(base['review']['report'])
    errors = validate_report(report, evidence)
    if errors:
        raise ValueError('Report evidence mismatch: ' + '; '.join(errors))
    passages = audit['passages']
    ids = [p['id'] for p in passages]
    if len(ids) != len(set(ids)) or not required_policies(base) <= set(ids):
        raise ValueError('Missing or duplicated required policies')
    for p in passages:
        if hashlib.sha256(p['text'].encode('utf-8')).hexdigest() != APPROVED.get(p['id']):
            raise ValueError('Unapproved policy content: ' + p['id'])
    return base, evidence, passages


def select_rules(base, evidence, passages):
    """Only three narrow performance patterns; do not answer arbitrary questions."""
    if base['classification']['category'] != 'performance':
        return [], []
    delta = evidence['percentage_changes']
    fields = ('impressions', 'clicks', 'conversions', 'spend_usd')
    if not all(type(delta.get(k)) in (int, float) and math.isfinite(delta[k]) for k in fields):
        return [], []
    imps, clicks, conversions, spend = (delta[k] for k in fields)
    kpis = ('ctr_percent', 'conversion_rate_percent', 'cpa_usd', 'cpc_usd')
    before, after = evidence['baseline_kpis'], evidence['current_kpis']
    if not all(type(d.get(k)) in (int, float) and math.isfinite(d[k])
               for d in (before, after) for k in kpis):
        return [], []
    stable = all(before[k] == after[k] for k in kpis)
    types = {row['change_type'] for row in evidence['recorded_changes']}
    rules, recommendations = [], []
    def add(rule, advice, *ids):
        rules.append(rule)
        recommendations.append({'advice': advice, 'source_ids': list(ids)})

    if 'budget' in types and spend < 0 and imps == clicks == conversions == spend and stable:
        add('budget_scaling', 'The proportional volume and spending declines with stable efficiency are consistent with budget scaling. Verify equivalent measurement windows and the business intent of the recorded budget change; causation is unproven.', 'OPS-101', 'KPI-401', 'FIN-201')
        add('budget_authorization', 'Do not restore the budget or change bids without explicit approval by an authorized human. Document rationale, impact, validation and rollback plans before a proposed change.', 'FIN-201', 'CHG-501')
    elif conversions < 0 and imps == clicks == spend == 0:
        add('conversion_anomaly', 'Verify comparable measurement windows, tracking events, attribution windows and recent creative or configuration changes. Treat recorded events as hypotheses, not proof of causation.', 'OPS-101', 'KPI-401')
        if types & {'tracking', 'creative'}:
            add('rollback_authorization', 'Do not revert tracking or change configuration based solely on this investigation. An authorized operator, documented rationale, impact assessment, validation and rollback plans are required.', 'CHG-501')
    elif (imps >= 0 and clicks >= 0 and conversions >= 0 and spend == 0
          and after['ctr_percent'] >= before['ctr_percent']
          and after['conversion_rate_percent'] >= before['conversion_rate_percent']
          and after['cpa_usd'] <= before['cpa_usd'] and after['cpc_usd'] <= before['cpc_usd']):
        add('unsupported_decline', 'Available snapshots do not demonstrate deterioration in these measured indicators. Ask for the customer’s specific metrics and timeframe, check data freshness and compare equivalent periods. Do not rule out problems outside the available data.', 'OPS-101', 'KPI-401')
    if not recommendations:
        return [], []
    add('human_review', 'Send this limited advisory to human review. Queue placement does not authorize operational changes.', 'OPS-102')
    # Also reject missing citations, even if a rule was selected.
    check_advisory(json.dumps({'status': 'advisory', 'recommendations': recommendations}), passages)
    return rules, recommendations


def resolve(audit):
    """No model retries. Preserve raw V3 result, never recover an invalid output as success."""
    started = time.perf_counter()
    result = {'ruleset': RULESET, 'campaign_id': audit.get('campaign_id'),
              'status': 'failed', 'route': HUMAN, 'advisory_source': 'none',
              'fallback_used': False, 'original_policy_status': audit.get('policy_status'),
              'original_audit': audit}
    try:
        # The original V3 pipeline may have generated a validly cited answer.
        # Do not publish it through this wrapper if the policy text is unapproved.
        if audit.get('stage') != 'policy_advisory' or audit.get('policy_version') != 'v3':
            raise ValueError('Not an eligible V3 policy-stage result')
        if audit.get('status') == 'completed' and audit.get('policy_status') == 'advisory':
            _, _, passages = verified_context(audit)
            checked = check_advisory(audit['raw_policy_output'], passages)
            if checked != audit['policy_advisory'] or checked['status'] != 'advisory':
                raise ValueError('Original advisory mismatch')
            result.update(status='completed', advisory_source='model', advisory=checked)
        elif (audit.get('status') == 'failed' and audit.get('policy_status') == 'insufficient'
              and audit.get('error') == 'ValueError: Insufficient policy evidence'):
            base, evidence, passages = verified_context(audit)
            checked = check_advisory(audit['raw_policy_output'], passages)
            if checked != {'status': 'insufficient', 'recommendations': []} or checked != audit['policy_advisory']:
                raise ValueError('Original abstention mismatch')
            rules, recommendations = select_rules(base, evidence, passages)
            if not rules:
                raise ValueError('No applicable deterministic fallback rule')
            result.update(status='fallback_advisory', advisory_source='deterministic_rules',
                          fallback_used=True, rule_ids=rules,
                          advisory={'status': 'advisory', 'recommendations': recommendations})
        else:
            raise ValueError('Original failure is not eligible for fallback')
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        result['error'] = f'{type(exc).__name__}: {exc}'
    result['resolution_seconds'] = round(time.perf_counter() - started, 6)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, help='Replay a saved V3 audit without LLM calls')
    parser.add_argument('--campaign')
    parser.add_argument('--ticket')
    args = parser.parse_args()
    if args.artifact:
        if args.campaign is not None or args.ticket is not None:
            parser.error('Choose artifact replay or campaign and ticket, not both')
        audit = json.loads(args.artifact.read_text(encoding='utf-8-sig'))
        result = resolve(audit)
        result['source_artifact'] = args.artifact.name
        result['execution_mode'] = 'artifact_replay'
    else:
        if args.campaign is None or args.ticket is None:
            parser.error('Provide --campaign and --ticket, or --artifact')
        started = time.perf_counter()
        result = resolve(run_policy_pipeline(args.campaign, args.ticket))
        result['execution_mode'] = 'live_pipeline'
        result['total_latency_seconds'] = round(time.perf_counter() - started, 3)
    path = ROOT / f'resilient_policy_{time.time_ns()}.json'
    path.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k != 'original_audit'}, indent=2, ensure_ascii=True))
    print(f'Evidence saved to {path}')
    return int(result['status'] == 'failed')


if __name__ == '__main__':
    raise SystemExit(main())
