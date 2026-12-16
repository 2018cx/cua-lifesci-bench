"""Repo-grounded task: chr22 variant review from igvteam/igv.js test VCF with IGV + Calc."""
from __future__ import annotations
import json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info, build_ods, ods_has_chart, zip_text  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.3'

DESCRIPTION = (
    "你是一名统计遗传学研究员，使用 Python 解析真实 1000 Genomes chr22 VCF（来自 igvteam/igv.js 仓库 test/data/vcf/genotypes.vcf），并在 **IGV 图形界面** 与 **LibreOffice Calc** 中完成位点复核。\n"
    "输入（/home/cua/data/）：genotypes.vcf（743 个变异、11 个样本，CHROM 为 22）；chr22.mini.fa 与 chr22.mini.fa.fai（供 IGV 使用的本地最小参考基因组，contig 名 22）。\n\n"
    "任务步骤：\n"
    "1. 解析 VCF，写出 /home/cua/out/variant_summary.json，字段：n_variants, chrom, n_samples, sample_names(VCF 列顺序数组), min_pos, max_pos, n_snp(REF/ALT 均为单碱基，多等位 SNP 计入), n_indel, n_multiallelic(ALT 含逗号), total_sample_alt_alleles(全部样本 GT 中非 0 等位基因总数), overall_sample_alt_fraction(=total_sample_alt_alleles/(n_variants*n_samples*2),4 位小数), lead_rsid, lead_pos, lead_ref, lead_alt, lead_info_af, lead_info_dp（lead 取 INFO 中 AF 最大者，并列取 POS 最小者）。\n"
    "2. 写出 /home/cua/out/sample_stats.csv：列 sample,n_alt_alleles,n_het,n_hom_alt,n_hom_ref,alt_fraction；按 VCF 样本列顺序；het 为两个等位基因不同且都非缺失，hom_alt 为两个相同非 0 等位基因，alt_fraction=n_alt_alleles/(2*n_variants) 保留 4 位小数。\n"
    "3. 在 IGV 中加载本地基因组 chr22.mini.fa 与 genotypes.vcf，导航到 lead 变异附近（以其为中心 ±1500 bp 左右），保存快照 /home/cua/out/igv_review.png（至少 1000x600）并保存 IGV 会话 /home/cua/out/igv_session.xml（需记录 genome、含 lead 变异的 locus 与 genotypes.vcf 资源）。\n"
    "4. 在 LibreOffice Calc 中基于 sample_stats.csv 制作含柱状图的 /home/cua/out/variant_review.ods（图表可用 alt_fraction 或 n_alt_alleles，必须含图表对象）。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='igv-chr22-variant-review', description=DESCRIPTION,
                    metadata={'software': 'IGV + Python + LibreOffice Calc', 'workflow': 'D4,T8', 'domain': 'repo-bio', 'source_repo': 'igvteam/igv.js'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_file(f'{IN_DIR}/genotypes.vcf', (ASSETS / 'genotypes.vcf').read_text(encoding='utf-8'))
    await session.write_bytes(f'{IN_DIR}/chr22.mini.fa.gz', (ASSETS / 'chr22.mini.fa.gz').read_bytes())
    await session.write_file(f'{IN_DIR}/chr22.mini.fa.fai', (ASSETS / 'chr22.mini.fa.fai').read_text(encoding='utf-8'))
    await session.run_command(f'gzip -df {IN_DIR}/chr22.mini.fa.gz', check=False)

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json, csv',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'lines=[l.rstrip() for l in open(IN+"/genotypes.vcf") if l.strip()]',
        'hdr=[l for l in lines if l.startswith("#CHROM")][0].split(chr(9))',
        'samples=hdr[9:]',
        'recs=[l.split(chr(9)) for l in lines if not l.startswith("#")]',
        'def info_get(r,key):',
        '    for kv in r[7].split(";"):',
        '        if kv.startswith(key+"="): return kv.split("=",1)[1]',
        '    return None',
        'n=len(recs); maxpos=max(int(r[1]) for r in recs)',
        'snp=indel=multi=0',
        'for r in recs:',
        '    ref=r[3]; alts=r[4].split(",")',
        '    if "," in r[4]: multi+=1',
        '    if len(ref)==1 and all(len(a)==1 for a in alts): snp+=1',
        '    else: indel+=1',
        'stats={s:{"n_alt_alleles":0,"n_het":0,"n_hom_alt":0,"n_hom_ref":0,"n_missing":0} for s in samples}',
        'total_alt=0',
        'for r in recs:',
        '    fmt=r[8].split(":"); gi=fmt.index("GT") if "GT" in fmt else 0',
        '    for j,s in enumerate(samples):',
        '        gt=r[9+j].split(":")[gi] if len(r)>9+j else "."',
        '        alleles=gt.replace("|","/").split("/")',
        '        st=stats[s]',
        '        if any(a=="." for a in alleles): st["n_missing"]+=1; continue',
        '        alt=sum(1 for a in alleles if a!="0")',
        '        st["n_alt_alleles"]+=alt; total_alt+=alt',
        '        if alt==0: st["n_hom_ref"]+=1',
        '        elif len(set(alleles))==2: st["n_het"]+=1',
        '        else: st["n_hom_alt"]+=1',
        'best=None',
        'for r in recs:',
        '    try: af=float(info_get(r,"AF"))',
        '    except Exception: af=-1.0',
        '    pos=int(r[1]); dp=int(info_get(r,"DP") or 0)',
        '    if best is None or af>best[0] or (af==best[0] and pos<best[1]): best=(af,pos,r,dp)',
        'af,pos,r,dp=best',
        'summary={"n_variants":n,"chrom":recs[0][0],"n_samples":len(samples),"sample_names":samples,"min_pos":min(int(r[1]) for r in recs),"max_pos":maxpos,"n_snp":snp,"n_indel":indel,"n_multiallelic":multi,"total_sample_alt_alleles":total_alt,"overall_sample_alt_fraction":round(total_alt/(n*len(samples)*2),4),"lead_rsid":r[2],"lead_pos":pos,"lead_ref":r[3],"lead_alt":r[4],"lead_info_af":af,"lead_info_dp":dp}',
        'json.dump(summary, open(OUT+"/variant_summary.json","w"), indent=2)',
        'rows=["sample,n_alt_alleles,n_het,n_hom_alt,n_hom_ref,alt_fraction"]',
        'for s in samples:',
        '    st=stats[s]',
        '    rows.append("%s,%d,%d,%d,%d,%.4f" % (s, st["n_alt_alleles"], st["n_het"], st["n_hom_alt"], st["n_hom_ref"], st["n_alt_alleles"]/(2*n)))',
        'open(OUT+"/sample_stats.csv","w").write(chr(10).join(rows)+chr(10))',
    ]
    await session.write_file('/tmp/solve_variants.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_variants.py > /tmp/vcf_solve.log 2>&1', check=False)
    lead = e['summary']['lead_pos']
    batch = ['genome %s/chr22.mini.fa' % IN_DIR, 'load %s/genotypes.vcf' % IN_DIR,
             'goto 22:%d-%d' % (max(1, lead - 1500), lead + 1500), 'snapshotDirectory %s' % OUT_DIR,
             'snapshot igv_review.png', 'saveSession %s/igv_session.xml' % OUT_DIR, 'exit']
    await session.write_file('/tmp/igv_batch.txt', '\n'.join(batch) + '\n')
    await session.run_command('timeout 130 xvfb-run -a -s "-screen 0 1400x1000x24" igv -b /tmp/igv_batch.txt > /tmp/igv_solve.log 2>&1', check=False)
    rows = [[r['sample'], r['alt_fraction'], r['n_alt_alleles']] for r in e['sample_stats']]
    sheet = [['sample', 'alt_fraction', 'n_alt_alleles']] + rows
    await session.write_bytes(f'{OUT_DIR}/variant_review.ods', build_ods({'SampleStats': sheet}, chart=True))

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); exp_s = e['summary']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    j = await _read('variant_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in exp_s.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                try:
                    if isinstance(v, list): ok = ([str(x) for x in gv] == [str(x) for x in v])
                    elif isinstance(v, int) and not isinstance(v, bool): ok = (int(gv) == v)
                    elif isinstance(v, float): ok = (abs(float(gv) - v) <= max(0.01 * abs(v), 0.001))
                    else: ok = (str(gv).strip() == str(v))
                    if ok: passed += 1
                except Exception:
                    pass
            score += 0.35 * passed / total if total else 0.0
        except Exception:
            pass
    txt = await _read('sample_stats.csv')
    if txt:
        try:
            rows = parse_csv(txt); exp_rows = e['sample_stats']
            if [r.get('sample') for r in rows] == [r['sample'] for r in exp_rows]:
                score += 0.06
                ok = 0
                for g, r in zip(rows, exp_rows):
                    try:
                        if int(float(g['n_alt_alleles'])) == r['n_alt_alleles'] and int(float(g['n_het'])) == r['n_het'] and int(float(g['n_hom_alt'])) == r['n_hom_alt'] and int(float(g['n_hom_ref'])) == r['n_hom_ref'] and abs(float(g['alt_fraction']) - r['alt_fraction']) <= 0.002:
                            ok += 1
                    except Exception:
                        pass
                score += 0.19 * ok / len(exp_rows)
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/variant_review.ods'):
            data = await session.read_bytes(f'{OUT_DIR}/variant_review.ods')
            if ods_has_chart(data):
                score += 0.10
                body = zip_text(data) or ''
                if 'HG00096' in body:
                    score += 0.05
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/igv_review.png'):
            b = await session.read_bytes(f'{OUT_DIR}/igv_review.png')
            info = png_info(b)
            if info and info[0] >= 1000 and info[1] >= 600:
                score += 0.06
            if len(b) >= 8000:
                score += 0.04
    except Exception:
        pass
    x = await _read('igv_session.xml')
    if x:
        try:
            root = ET.fromstring(x)
            if root.tag == 'Session':
                score += 0.03
                genome = root.attrib.get('genome', '')
                if 'chr22.mini.fa' in genome:
                    score += 0.04
                locus = root.attrib.get('locus', '')
                m = re.match(r'22:(\d+)-(\d+)$', locus.strip())
                if m:
                    s0, s1 = int(m.group(1)), int(m.group(2))
                    if s0 <= exp_s['lead_pos'] <= s1 and (s1 - s0) <= 20000:
                        score += 0.05
                paths = [r.attrib.get('path', '') for r in root.findall('.//Resource')]
                if any(p.endswith('genotypes.vcf') for p in paths):
                    score += 0.03
        except Exception:
            pass
    return [round(score, 3)]