#!/usr/bin/env python3
"""Build synthetic genome + GWAS VCF + BED for igv-lead-snp-review."""
import json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent

def main():
    assets = HERE / 'assets'; assets.mkdir(parents=True, exist_ok=True)
    ref = HERE / 'reference'; ref.mkdir(parents=True, exist_ok=True)
    random.seed(7)
    n = 60000; line = 60
    seq = ''.join(random.choice('ACGT') for _ in range(n))
    with open(assets / 'genome.fa', 'w') as f:
        f.write('>chr1\n')
        for i in range(0, n, line):
            f.write(seq[i:i + line] + '\n')
    (assets / 'genome.fa.fai').write_text('chr1\t%d\t6\t%d\t%d\n' % (n, line, line + 1))
    positions = sorted(random.sample(range(2000, n - 2000), 40))
    pvals = [random.uniform(1e-4, 1e-2) for _ in positions]
    lead_idx = 17
    pvals[lead_idx] = 3.2e-9
    vcf = ['##fileformat=VCFv4.2', '##contig=<ID=chr1,length=%d>' % n,
           '##INFO=<ID=PVAL,Number=1,Type=Float,Description="GWAS p-value">',
           '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
           '#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSAMPLE']
    rows = []
    for pos, pv in zip(positions, pvals):
        refbase = seq[pos - 1]
        alt = 'A' if refbase != 'A' else 'G'
        rsid = 'rs%d' % (100000 + pos)
        gt = random.choice(['0/0', '0/1', '1/1'])
        rows.append({'chrom': 'chr1', 'pos': pos, 'rsid': rsid, 'ref': refbase, 'alt': alt, 'pvalue': pv})
        vcf.append('chr1\t%d\t%s\t%s\t%s\t100\tPASS\tPVAL=%.3e\tGT\t%s' % (pos, rsid, refbase, alt, pv, gt))
    (assets / 'lead_snps.vcf').write_text('\n'.join(vcf) + '\n')
    bed = []
    for s in range(5000, 55000, 8000):
        bed.append('chr1\t%d\t%d\tGENE_%d' % (s, s + 3000, s))
    (assets / 'genes.bed').write_text('\n'.join(bed) + '\n')
    lead = rows[lead_idx]
    exp = {'lead': lead, 'n_variants': len(rows)}
    (ref / 'expected.json').write_text(json.dumps(exp, indent=2) + '\n')
    print('lead', lead['pos'], lead['rsid'], lead['pvalue'])

if __name__ == '__main__':
    main()