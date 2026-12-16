"""GUI-centered task: review GWAS lead SNP in IGV and save snapshot + session."""
from __future__ import annotations
import json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.gui_viz_lib import png_info  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.1'

DESCRIPTION = (
    "你是一名统计遗传学研究员，主要使用 **IGV (Integrative Genomics Viewer) 图形界面** 审查一个 GWAS 位点区域（可少量脚本辅助读取 VCF 中最小 p 值）。\n"
    "输入（/home/cua/data/）：genome.fa 与 genome.fa.fai（自建 chr1 60kb 参考基因组）；lead_snps.vcf（40 个变异，INFO 中 PVAL 为 GWAS p 值）；genes.bed（基因区间注释）。\n\n"
    "任务步骤：\n"
    "1. 在 IGV 中加载本地基因组 genome.fa（Genomes > Load Genome from File），再加载 lead_snps.vcf 与 genes.bed 轨道。\n"
    "2. 找出 VCF 中 PVAL 最小的 lead SNP，写出 /home/cua/out/lead_snp.json：{\"chrom\": \"chr1\", \"pos\": int, \"rsid\": str, \"ref\": str, \"alt\": str, \"pvalue\": float}。\n"
    "3. 在 IGV 中导航到 lead SNP 附近区域（建议以 lead SNP 为中心 ±1500 bp 左右），让变异轨道与基因轨道都可见。\n"
    "4. 保存该区域快照到 /home/cua/out/igv_review.png（至少 1000x600，需包含 VCF 与 BED 轨道）。\n"
    "5. 通过 File > Save Session 保存 IGV 会话到 /home/cua/out/igv_session.xml（XML 中需记录本地 genome、含 lead SNP 的 locus 区间，以及 lead_snps.vcf 与 genes.bed 两个资源）。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='igv-lead-snp-review', description=DESCRIPTION,
                    metadata={'software': 'IGV', 'workflow': 'D4,T8', 'domain': 'bioinformatics-gui'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('genome.fa', 'genome.fa.fai', 'lead_snps.vcf', 'genes.bed'):
        await session.write_file(f'{IN_DIR}/{n}', (ASSETS / n).read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp(); L = e['lead']
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    await session.write_file(f'{OUT_DIR}/lead_snp.json', json.dumps(L, indent=2) + '\n')
    start = max(1, L['pos'] - 1500); end = L['pos'] + 1500
    batch = ['genome %s/genome.fa' % IN_DIR, 'load %s/lead_snps.vcf' % IN_DIR, 'load %s/genes.bed' % IN_DIR,
             'goto chr1:%d-%d' % (start, end), 'snapshotDirectory %s' % OUT_DIR,
             'snapshot igv_review.png', 'saveSession %s/igv_session.xml' % OUT_DIR, 'exit']
    await session.write_file('/tmp/igv_batch.txt', '\n'.join(batch) + '\n')
    await session.run_command('timeout 130 xvfb-run -a -s "-screen 0 1400x1000x24" igv -b /tmp/igv_batch.txt > /tmp/igv_solve.log 2>&1', check=False)

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); L = e['lead']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    j = await _read('lead_snp.json')
    if j:
        try:
            g = json.loads(j)
            if str(g.get('chrom', '')).strip() == L['chrom']:
                score += 0.05
            if int(g.get('pos', -1)) == L['pos']:
                score += 0.12
            if str(g.get('rsid', '')).strip().lower() == L['rsid'].lower():
                score += 0.10
            if abs(float(g.get('pvalue', -1)) - L['pvalue']) <= max(1e-6 * abs(L['pvalue']), 1e-12):
                score += 0.08
            if str(g.get('ref', '')).strip().upper() == L['ref'] and str(g.get('alt', '')).strip().upper() == L['alt']:
                score += 0.05
        except Exception:
            pass
    x = await _read('igv_session.xml')
    if x:
        try:
            root = ET.fromstring(x)
            if root.tag == 'Session':
                score += 0.05
                genome = root.attrib.get('genome', '')
                if 'genome.fa' in genome:
                    score += 0.08
                locus = root.attrib.get('locus', '')
                m = re.match(r'chr1:(\d+)-(\d+)$', locus.strip())
                if m:
                    s0, s1 = int(m.group(1)), int(m.group(2))
                    if s0 <= L['pos'] <= s1 and (s1 - s0) <= 20000:
                        score += 0.12
                paths = []
                for r in root.findall('.//Resource'):
                    paths.append((r.attrib.get('path', ''), r.attrib.get('type', '').lower()))
                has_vcf = any(p.endswith('lead_snps.vcf') and t == 'vcf' for p, t in paths)
                has_bed = any(p.endswith('genes.bed') and t == 'bed' for p, t in paths)
                if has_vcf and has_bed:
                    score += 0.10
                elif has_vcf or has_bed:
                    score += 0.04
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/igv_review.png'):
            b = await session.read_bytes(f'{OUT_DIR}/igv_review.png')
            info = png_info(b)
            if info and info[0] >= 1000 and info[1] >= 600:
                score += 0.15
            if len(b) >= 8000:
                score += 0.10
    except Exception:
        pass
    return [round(score, 3)]