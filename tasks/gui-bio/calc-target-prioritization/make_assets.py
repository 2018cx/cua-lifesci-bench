#!/usr/bin/env python3
"""Prepare assets and expected results for calc-target-prioritization."""
import json, math, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'bioinformatics' / 'target-prioritization' / 'assets' / 'evidence.csv'

def parse_csv(text):
    lines = [l for l in text.strip().splitlines() if l.strip()]
    head = lines[0].split(',')
    return [dict(zip(head, l.split(','))) for l in lines[1:]]

def minmax(vals):
    lo, hi = min(vals), max(vals)
    return [0.0] * len(vals) if hi - lo < 1e-12 else [(v - lo) / (hi - lo) for v in vals]

def analyze(rows):
    elig = [r for r in rows if float(r['baseline_expression']) >= 1.0 and float(r['safety_penalty']) <= 0.6]
    G = minmax([-math.log10(float(r['gwas_p'])) for r in elig])
    D = minmax([-float(r['depmap_effect']) for r in elig])
    E = minmax([float(r['expression_specificity']) for r in elig])
    T = minmax([float(r['tractability_score']) for r in elig])
    S = minmax([float(r['safety_penalty']) for r in elig])
    out = []
    order = ['genetics', 'dependency', 'specificity', 'tractability']
    for i, r in enumerate(elig):
        contrib = {'genetics': 0.35 * G[i], 'dependency': 0.25 * D[i], 'specificity': 0.20 * E[i], 'tractability': 0.20 * T[i]}
        comp = sum(contrib.values()) - 0.15 * S[i]
        best = max(order, key=lambda k: (contrib[k], -order.index(k)))
        out.append({'gene': r['gene'], 'composite': comp, 'genetics_score': G[i], 'dependency_score': D[i],
                    'specificity_score': E[i], 'tractability_score': T[i], 'safety_penalty': S[i], 'top_evidence': best})
    out.sort(key=lambda x: (-x['composite'], x['gene']))
    for i, r in enumerate(out, 1):
        r['rank'] = i
    return out

def main():
    (HERE / 'assets').mkdir(parents=True, exist_ok=True)
    (HERE / 'reference').mkdir(parents=True, exist_ok=True)
    if OLD.exists() and OLD.resolve() != (HERE / 'assets' / 'evidence.csv').resolve():
        shutil.copyfile(OLD, HERE / 'assets' / 'evidence.csv')
    rows = parse_csv((HERE / 'assets' / 'evidence.csv').read_text())
    out = analyze(rows)
    for r in out:
        for k in ('composite', 'genetics_score', 'dependency_score', 'specificity_score', 'tractability_score', 'safety_penalty'):
            r[k] = round(r[k], 4)
    shortlist = {'n_eligible': len(out), 'top10': [{'rank': r['rank'], 'gene': r['gene'], 'composite': r['composite'], 'top_evidence': r['top_evidence']} for r in out[:10]]}
    summary = {'top_gene': out[0]['gene'], 'top_composite': out[0]['composite']}
    exp = {'ranking': out, 'shortlist': shortlist, 'summary': summary}
    (HERE / 'reference' / 'expected.json').write_text(json.dumps(exp, indent=2) + '\n')
    print(summary, 'eligible', len(out))

if __name__ == '__main__':
    main()