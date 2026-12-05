"""Read local AegisOps demo artifacts; no network or model calls."""
import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent


def read_json(path):
    with Path(path).open(encoding='utf-8-sig') as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError('Expected a JSON object')
    return data


def artifacts(pattern, root=ROOT):
    return sorted(Path(root).glob(pattern), key=lambda p: p.name, reverse=True)


def latest(pattern, root=ROOT):
    paths = artifacts(pattern, root)
    return read_json(paths[0]) if paths else None


def classification_rows(root=ROOT):
    rows = []
    for file, label in [('baseline.json','V1 initial'), ('baseline_repeat.json','V1 repeat'),
                        ('prompt_v2.json','V2 development'), ('prompt_v3.json','V3 development'),
                        ('validation_v3.json','V3 validation')]:
        p = Path(root) / file
        if not p.is_file():
            continue
        m = read_json(p)['metrics']
        rows.append({'Experiment': label, 'Tickets': m['total_tests'],
                     'Category (%)': round(m['category_accuracy']*100,2),
                     'Priority (%)': round(m['priority_accuracy']*100,2),
                     'Schema (%)': round(m['schema_success_rate']*100,2),
                     'Scored routing (%)': round(m['routing_accuracy']*100,2),
                     'Mean seconds': m['average_latency_seconds']})
    return rows


def replay_rows(data):
    rows = []
    for version in ('v1','v2','v3'):
        records = [r for r in data['records'] if r['variant']==version and r['campaign_id']!='NEGATIVE_CONTROL']
        if not records:
            continue
        counts = Counter(r['outcome'] for r in records)
        rows.append({'Version':version, 'Requests':len(records), 'Advisories':counts['advisory'],
                     'Insufficient':counts['insufficient'], 'Errors':counts['error'],
                     'Advisory (%)': round(100*counts['advisory']/len(records),2),
                     'Mean seconds':round(sum(r['latency_seconds'] for r in records)/len(records),3)})
    return rows


def stages(record):
    original = record.get('original_audit', {})
    base = original.get('base_pipeline', {})
    rows = [{'Stage':k.replace('_',' ').title(), 'Seconds':v} for k,v in base.get('stage_seconds',{}).items()]
    if 'policy_advisory' in original.get('stage_seconds',{}):
        rows.append({'Stage':'Policy advisory','Seconds':original['stage_seconds']['policy_advisory']})
    if 'resolution_seconds' in record:
        rows.append({'Stage':'Restricted resolution','Seconds':record['resolution_seconds']})
    return rows


def released_advice(record):
    """Display gate, not a new security verification or authentication mechanism."""
    if (record.get('status') != 'restricted_advisory' or record.get('route') != 'HUMAN_REVIEW'
        or record.get('source_verified') is not True or record.get('advisory_source') != 'approved_rules'
        or record.get('model_prose_released') is not False):
        return []
    return record.get('advisory',{}).get('recommendations',[])
