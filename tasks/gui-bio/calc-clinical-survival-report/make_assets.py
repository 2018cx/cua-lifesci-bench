#!/usr/bin/env python3
"""Prepare assets and expected results for calc-clinical-survival-report."""
import json, math, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'bioinformatics' / 'clinical-cohort-survival' / 'assets' / 'patients.csv'

def parse_csv(text):
    lines = [l for l in text.strip().splitlines() if l.strip()]
    head = lines[0].split(',')
    return [dict(zip(head, l.split(','))) for l in lines[1:]]

def km_curve(rows):
    times = sorted({int(r['os_time_days']) for r in rows if int(r['os_event']) == 1})
    n = len(rows); s = 1.0
    curve = [{'time_days': 0, 'at_risk': n, 'events': 0, 'survival': 1.0}]
    for t in times:
        at_risk = sum(1 for r in rows if int(r['os_time_days']) >= t)
        events = sum(1 for r in rows if int(r['os_time_days']) == t and int(r['os_event']) == 1)
        s *= (1.0 - events / at_risk)
        curve.append({'time_days': t, 'at_risk': at_risk, 'events': events, 'survival': s})
    return curve

def median(curve):
    for row in curve:
        if row['time_days'] > 0 and row['survival'] <= 0.5:
            return row['time_days']
    return None

def surv_at(curve, t):
    s = 1.0
    for row in curve:
        if row['time_days'] <= t:
            s = row['survival']
    return s

def analyze(rows):
    arms = sorted({r['arm'] for r in rows})
    curves = {a: km_curve([r for r in rows if r['arm'] == a]) for a in arms}
    km_rows = []
    for a in arms:
        for row in curves[a]:
            km_rows.append(dict(arm=a, **row))
    r1 = [r for r in rows if r['arm'] == 'treatment']
    r2 = [r for r in rows if r['arm'] == 'control']
    times = sorted({int(r['os_time_days']) for r in rows if int(r['os_event']) == 1})
    O1 = sum(1 for r in r1 if int(r['os_event']) == 1)
    E1 = 0.0; V = 0.0
    for t in times:
        n1 = sum(1 for r in r1 if int(r['os_time_days']) >= t)
        n2 = sum(1 for r in r2 if int(r['os_time_days']) >= t)
        d1 = sum(1 for r in r1 if int(r['os_time_days']) == t and int(r['os_event']) == 1)
        d2 = sum(1 for r in r2 if int(r['os_time_days']) == t and int(r['os_event']) == 1)
        d = d1 + d2; n = n1 + n2
        if n > 0: E1 += n1 * d / n
        if n > 1: V += n1 * n2 * d * (n - d) / (n * n * (n - 1))
    stat = ((O1 - E1) ** 2 / V) if V > 0 else 0.0
    pval = math.erfc(math.sqrt(stat / 2.0))
    def rate(rs, col, yes):
        return sum(1 for r in rs if str(r[col]) == yes) / len(rs) if rs else 0.0
    summary = {
        'median_os_treatment': median(curves.get('treatment', [])),
        'median_os_control': median(curves.get('control', [])),
        'surv_180_treatment': surv_at(curves.get('treatment', []), 180),
        'surv_180_control': surv_at(curves.get('control', []), 180),
        'logrank_stat': stat, 'logrank_p': pval,
        'response_rate_treatment': rate(r1, 'response', 'yes'),
        'response_rate_control': rate(r2, 'response', 'yes'),
        'ae3_rate_treatment': rate(r1, 'ae_grade3', '1'),
        'ae3_rate_control': rate(r2, 'ae_grade3', '1'),
    }
    sub_rows = []
    for bio in sorted({r['biomarker'] for r in rows}):
        for arm in arms:
            sub = [r for r in rows if r['biomarker'] == bio and r['arm'] == arm]
            resp = sum(1 for r in sub if r['response'] == 'yes')
            sub_rows.append({'biomarker': bio, 'arm': arm, 'n': len(sub), 'responders': resp, 'response_rate': resp / len(sub) if sub else 0.0})
    return km_rows, summary, sub_rows

def main():
    (HERE / 'assets').mkdir(parents=True, exist_ok=True)
    (HERE / 'reference').mkdir(parents=True, exist_ok=True)
    if OLD.exists() and OLD.resolve() != (HERE / 'assets' / 'patients.csv').resolve():
        shutil.copyfile(OLD, HERE / 'assets' / 'patients.csv')
    rows = parse_csv((HERE / 'assets' / 'patients.csv').read_text())
    km_rows, summary, sub_rows = analyze(rows)
    for r in km_rows:
        r['survival'] = round(r['survival'], 4)
    for r in sub_rows:
        r['response_rate'] = round(r['response_rate'], 4)
    summary = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in summary.items()}
    exp = {'km_rows': km_rows, 'summary': summary, 'subgroup': sub_rows}
    (HERE / 'reference' / 'expected.json').write_text(json.dumps(exp, indent=2) + '\n')
    print(json.dumps(summary))

if __name__ == '__main__':
    main()