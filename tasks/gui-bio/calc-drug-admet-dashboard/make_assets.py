#!/usr/bin/env python3
"""Prepare assets and expected results for calc-drug-admet-dashboard."""
import json, math, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'bioinformatics' / 'drug-target-selectivity' / 'assets'

def parse_csv(text):
    lines = [l for l in text.strip().splitlines() if l.strip()]
    head = lines[0].split(',')
    return [dict(zip(head, l.split(','))) for l in lines[1:]]

def analyze(props, aff, td):
    assoc = {r['target']: float(r['disease_assoc']) for r in td}
    by_drug = {}
    for r in aff:
        by_drug.setdefault(r['drug_id'], []).append({'target': r['target'], 'aff': float(r['affinity_nm'])})
    prop_by = {r['drug_id']: r for r in props}
    prof = []; druglike = {}
    for d in sorted(props, key=lambda r: r['drug_id']):
        did = d['drug_id']
        rows = sorted(by_drug.get(did, []), key=lambda x: (x['aff'], x['target']))
        best = rows[0]; second = rows[1] if len(rows) > 1 else None
        pc = 9.0 - math.log10(best['aff'])
        fold = (second['aff'] / best['aff']) if second else 0.0
        dl = float(d['mw']) <= 500 and float(d['logp']) <= 5 and float(d['hbd']) <= 5 and float(d['hba']) <= 10
        druglike[did] = dl
        prof.append({'drug_id': did, 'drug_name': d['drug_name'], 'primary_target': best['target'], 'best_affinity_nm': round(best['aff'], 4), 'pchembl': round(pc, 4), 'selectivity_fold': round(fold, 4), 'druglike': 'true' if dl else 'false'})
    cands = []
    for target in sorted(assoc):
        best = None
        for did, rows in by_drug.items():
            if not druglike.get(did, False): continue
            for r in rows:
                if r['target'] != target: continue
                pc = 9.0 - math.log10(r['aff'])
                if best is None or pc > best['pchembl'] or (pc == best['pchembl'] and did < best['drug_id']):
                    best = {'target': target, 'drug_id': did, 'drug_name': prop_by[did]['drug_name'], 'pchembl': round(pc, 4), 'disease_assoc': round(assoc[target], 4), 'score': round(pc * assoc[target], 4)}
        if best: cands.append(best)
    cands.sort(key=lambda r: (-r['score'], r['target'], r['drug_id']))
    for i, r in enumerate(cands, 1): r['rank'] = i
    summary = {'n_drugs': len(props), 'n_druglike': sum(1 for v in druglike.values() if v), 'top_target': cands[0]['target'] if cands else '', 'top_drug': cands[0]['drug_id'] if cands else '', 'top_score': cands[0]['score'] if cands else 0.0}
    return prof, cands, summary

def main():
    (HERE / 'assets').mkdir(parents=True, exist_ok=True)
    (HERE / 'reference').mkdir(parents=True, exist_ok=True)
    for n in ('drug_properties.csv', 'drug_target_affinity.csv', 'target_disease.csv'):
        if (OLD / n).exists() and (OLD / n).resolve() != (HERE / 'assets' / n).resolve():
            shutil.copyfile(OLD / n, HERE / 'assets' / n)
    props = parse_csv((HERE / 'assets' / 'drug_properties.csv').read_text())
    aff = parse_csv((HERE / 'assets' / 'drug_target_affinity.csv').read_text())
    td = parse_csv((HERE / 'assets' / 'target_disease.csv').read_text())
    prof, cands, summary = analyze(props, aff, td)
    exp = {'profile': prof, 'candidates': cands, 'summary': summary}
    (HERE / 'reference' / 'expected.json').write_text(json.dumps(exp, indent=2) + '\n')
    print(json.dumps(summary))

if __name__ == '__main__':
    main()