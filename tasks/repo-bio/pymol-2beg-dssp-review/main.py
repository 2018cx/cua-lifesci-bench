"""Repo-grounded task: DSSP secondary-structure review of Biopython test structure 2BEG + PyMOL."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.3'

DESCRIPTION = (
    "你是一名结构生物学研究员，使用 Python（镜像预装 Biopython 1.88）分析 biopython/biopython 仓库 Tests/PDB/2BEG.pdb 与仓库 golden DSSP 注释文件 2BEG.dssp，并用 **PyMOL 图形界面** 出图。\n"
    "输入（/home/cua/data/）：2BEG.pdb（阿尔茨海默病 Aβ42 原纤维结构，5 条链 A-E）；2BEG.dssp（仓库提供的 DSSP 二级结构注释）。\n\n"
    "任务步骤：\n"
    "1. 解析 DSSP 文件（可用 Bio.PDB.DSSP.make_dssp_dict 或自行解析），定义：helix 为 DSSP 二级结构 H/G/I；strand 为 E/B；其余为 coil。对所有残基统计每个链的 n_residues、helix、strand、coil，并计算 mean_asa（DSSP 第 3 个字段 ACC 的均值，保留 2 位小数）。写出 /home/cua/out/secondary_structure.csv，列 chain,n_residues,helix,strand,coil,mean_asa，按 chain 升序。\n"
    "2. 用 Bio.PDB 解析 2BEG.pdb，统计模型数、链列表与原子总数。写出 /home/cua/out/dssp_summary.json，字段：n_chains, chain_ids, n_dssp_residues, total_helix, total_strand, total_coil, helix_fraction(=total_helix/n_dssp_residues,4 位小数), strand_fraction, dssp_ss_counts(原始 DSSP 字符计数对象), pdb_model_count, pdb_chain_ids, pdb_atom_count, highest_asa_chain(mean_asa 最大的链), lowest_asa_chain(mean_asa 最小的链)。\n"
    "3. 在 PyMOL 中打开 2BEG.pdb，隐藏水分子，蛋白以 cartoon 显示并按链着色（chainbow 或自定义颜色），白色背景，输出至少 1200x900 的 PNG 到 /home/cua/out/fibril.png。\n"
    "4. 保存 PyMOL 会话到 /home/cua/out/fibril.pse（必须包含 2BEG 结构）。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='pymol-2beg-dssp-review', description=DESCRIPTION,
                    metadata={'software': 'PyMOL + Biopython', 'workflow': 'D1,D6', 'domain': 'repo-bio', 'source_repo': 'biopython/biopython'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/2BEG.pdb', (ASSETS / '2BEG.pdb').read_bytes())
    await session.write_file(f'{IN_DIR}/2BEG.dssp', (ASSETS / '2BEG.dssp').read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json',
        'from collections import defaultdict, Counter',
        'from Bio.PDB import PDBParser',
        'from Bio.PDB.DSSP import make_dssp_dict',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'dssp = make_dssp_dict(IN+"/2BEG.dssp")[0]',
        'def cls(ss):',
        '    if ss in ("H","G","I"): return "helix"',
        '    if ss in ("E","B"): return "strand"',
        '    return "coil"',
        'chains=defaultdict(list); ss_counter=Counter(); asa=defaultdict(list)',
        'for key,val in dssp.items():',
        '    ch=key[0]; ss=val[1]; acc=float(val[2])',
        '    chains[ch].append(ss); ss_counter[ss]+=1; asa[ch].append(acc)',
        'rows=[]',
        'for ch in sorted(chains):',
        '    c=Counter(cls(x) for x in chains[ch])',
        '    rows.append({"chain":ch,"n_residues":len(chains[ch]),"helix":c["helix"],"strand":c["strand"],"coil":c["coil"],"mean_asa":round(sum(asa[ch])/len(asa[ch]),2)})',
        'cols=["chain","n_residues","helix","strand","coil","mean_asa"]',
        'lines=[",".join(cols)]',
        'for r in rows:',
        '    lines.append("%s,%d,%d,%d,%d,%.2f" % (r["chain"],r["n_residues"],r["helix"],r["strand"],r["coil"],r["mean_asa"]))',
        'open(OUT+"/secondary_structure.csv","w").write(chr(10).join(lines)+chr(10))',
        'total={k:sum(r[k] for r in rows) for k in ("n_residues","helix","strand","coil")}',
        'pdb=PDBParser(QUIET=True).get_structure("x", IN+"/2BEG.pdb")',
        'summary={"n_chains":len(rows),"chain_ids":sorted(chains),"n_dssp_residues":total["n_residues"],"total_helix":total["helix"],"total_strand":total["strand"],"total_coil":total["coil"],"helix_fraction":round(total["helix"]/total["n_residues"],4),"strand_fraction":round(total["strand"]/total["n_residues"],4),"dssp_ss_counts":dict(sorted(ss_counter.items())),"pdb_model_count":len(pdb),"pdb_chain_ids":sorted(c.id for c in pdb[0]),"pdb_atom_count":sum(1 for _ in pdb.get_atoms()),"highest_asa_chain":max(rows,key=lambda r:(r["mean_asa"],r["chain"]))["chain"],"lowest_asa_chain":min(rows,key=lambda r:(r["mean_asa"],r["chain"]))["chain"]}',
        'json.dump(summary, open(OUT+"/dssp_summary.json","w"), indent=2)',
    ]
    await session.write_file('/tmp/solve_dssp.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_dssp.py > /tmp/dssp_solve.log 2>&1', check=False)
    pml = [
        f'load {IN_DIR}/2BEG.pdb, fibril',
        'hide everything',
        'show cartoon, polymer.protein',
        'color chainbow, polymer.protein',
        'set bg_rgb, white',
        'orient polymer.protein',
        'zoom polymer.protein, 2',
        f'png {OUT_DIR}/fibril.png, width=1200, height=900, dpi=150, ray=1',
        f'save {OUT_DIR}/fibril.pse',
    ]
    await session.write_file('/tmp/solve_dssp.pml', '\n'.join(pml) + '\n')
    await session.run_command('pymol -cq /tmp/solve_dssp.pml > /tmp/pymol_dssp.log 2>&1', check=False)

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); exp_s = e['summary']; exp_rows = e['rows']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    txt = await _read('secondary_structure.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            if [r.get('chain') for r in rows] == [r['chain'] for r in exp_rows]:
                score += 0.10
                ok = 0
                for g, r in zip(rows, exp_rows):
                    try:
                        if int(float(g['n_residues'])) == r['n_residues'] and int(float(g['helix'])) == r['helix'] and int(float(g['strand'])) == r['strand'] and int(float(g['coil'])) == r['coil'] and abs(float(g['mean_asa']) - r['mean_asa']) <= 0.5:
                            ok += 1
                    except Exception:
                        pass
                score += 0.30 * ok / len(exp_rows)
        except Exception:
            pass
    j = await _read('dssp_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in exp_s.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                try:
                    if isinstance(v, list): ok = ([str(x) for x in gv] == [str(x) for x in v])
                    elif isinstance(v, dict): ok = (set(gv.keys()) == set(v.keys()) and all(int(gv[kk]) == int(v[kk]) for kk in v))
                    elif isinstance(v, int) and not isinstance(v, bool): ok = (int(gv) == v)
                    elif isinstance(v, float): ok = (abs(float(gv) - v) <= max(0.01 * abs(v), 0.001))
                    else: ok = (str(gv).strip() == str(v))
                    if ok: passed += 1
                except Exception:
                    pass
            score += 0.35 * passed / total if total else 0.0
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/fibril.png'):
            b = await session.read_bytes(f'{OUT_DIR}/fibril.png')
            info = png_info(b)
            if info and info[0] >= 1200 and info[1] >= 900 and len(b) >= 12000:
                score += 0.10
            elif info and info[0] >= 600 and len(b) >= 6000:
                score += 0.05
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/fibril.pse'):
            b = await session.read_bytes(f'{OUT_DIR}/fibril.pse')
            if len(b) >= 30000 and (b.startswith(b'}q') or b.startswith(b'\x80')) and (b'ATOM' in b or b'2BEG' in b or b'Ile' in b or b'ILE' in b):
                score += 0.15
    except Exception:
        pass
    return [round(score, 3)]