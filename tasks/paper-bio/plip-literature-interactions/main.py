"""Complex paper-grounded task: PLIP literature-validated protein-ligand interactions + PyMOL/Calc/Writer."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.desktop_image import desktop_image  # noqa: E402
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info, build_ods, build_odt, ods_has_chart, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = desktop_image()

CASES = [('1eve','E20:A:2001','E20'), ('1h2t','GDP:Z:1151','GDP'), ('1vsn','NFT:A:283','NFT')]

DESCRIPTION = (
    "你是一名计算结构药理研究员。使用镜像预装的 **PLIP 3.0.1**（pharmai/plip 论文代码）分析三个文献验证的蛋白-配体晶体复合物，并用 **PyMOL、LibreOffice Calc/Writer** 产出可视化与报告。\n"
    "输入（/home/cua/data/）：1eve.pdb（乙酰胆碱酯酶-多奈哌齐 E20）、1h2t.pdb（核帽结合复合物-GDP）、1vsn.pdb（组织蛋白酶 K-NFT）。\n\n"
    "任务步骤：\n"
    "1. 用 PLIP 逐个分析指定结合位点：1eve -> E20:A:2001，1h2t -> GDP:Z:1151，1vsn -> NFT:A:283。统计氢键（hbonds_pdon 与 hbonds_ldon 合并）、盐桥（saltbridge_pneg 与 saltbridge_lneg 合并）、π-cation（pication_paro 与 pication_laro 合并）、π-stacking、疏水接触（hydrophobic_contacts）。\n"
    "2. 写出 /home/cua/out/plip_interactions.json：顶层键为 1eve/1h2t/1vsn，每个含字段 binding_site、n_hbonds、hbond_residues（去重升序残基号）、n_saltbridges、saltbridge_residues、n_pication、pication_residues、n_pistacking、pistacking_residues、n_hydrophobic、hydrophobic_residues、total_interactions（五类计数之和）。\n"
    "3. 写出 /home/cua/out/interaction_counts.csv：列 complex,n_hbonds,n_hydrophobic,n_pistacking,n_pication,n_saltbridges,total_interactions；三行依次 1eve、1h2t、1vsn。\n"
    "4. 用 PyMOL 分别对三个复合物输出 /home/cua/out/complex_1eve.png 等（至少 1200x900，蛋白 cartoon + 配体 sticks，白色背景）并保存同名 .pse 会话文件。\n"
    "5. 在 Calc 中制作 /home/cua/out/interaction_dashboard.ods：整理三个复合物的各类相互作用计数并插入柱状图（必须含图表对象）。\n"
    "6. 在 Writer 中撰写 /home/cua/out/interaction_report.odt：写出三个复合物的关键文献验证残基（1EVE π-stacking Trp84/Trp279、π-cation Phe330；1H2T π-stacking Tyr20/Tyr43、氢键 Arg112、盐桥 Asp116；1VSN 氢键 Gly66）与相互作用计数。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='plip-literature-interactions', description=DESCRIPTION,
                    metadata={'software': 'PLIP + PyMOL + LibreOffice Calc/Writer', 'workflow': 'D1,T6', 'domain': 'paper-bio', 'source_repo': 'pharmai/plip'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('1eve.pdb', '1h2t.pdb', '1vsn.pdb'):
        await session.write_bytes(f'{IN_DIR}/{n}', (ASSETS / n).read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json',
        'from plip.structure.preparation import PDBComplex',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'cases=[("1eve","1eve.pdb","E20:A:2001"),("1h2t","1h2t.pdb","GDP:Z:1151"),("1vsn","1vsn.pdb","NFT:A:283")]',
        'out={}',
        'for name,pdb,bsid in cases:',
        '    c=PDBComplex(); c.load_pdb(IN+"/"+pdb)',
        '    for lig in c.ligands:',
        '        if ":".join([lig.hetid,lig.chain,str(lig.position)])==bsid: c.characterize_complex(lig)',
        '    s=c.interaction_sets[bsid]',
        '    def uniq(items): return sorted({int(x.resnr) for x in items})',
        '    hb=list(getattr(s,"hbonds_pdon",[]))+list(getattr(s,"hbonds_ldon",[]))',
        '    sb=list(getattr(s,"saltbridge_pneg",[]))+list(getattr(s,"saltbridge_lneg",[]))',
        '    pc=list(getattr(s,"pication_paro",[]))+list(getattr(s,"pication_laro",[]))',
        '    ps=list(getattr(s,"pistacking",[])); hy=list(getattr(s,"hydrophobic_contacts",[]))',
        '    out[name]={"binding_site":bsid,"n_hbonds":len(hb),"hbond_residues":uniq(hb),"n_saltbridges":len(sb),"saltbridge_residues":uniq(sb),"n_pication":len(pc),"pication_residues":uniq(pc),"n_pistacking":len(ps),"pistacking_residues":uniq(ps),"n_hydrophobic":len(hy),"hydrophobic_residues":uniq(hy),"total_interactions":len(hb)+len(sb)+len(pc)+len(ps)+len(hy)}',
        'json.dump(out, open(OUT+"/plip_interactions.json","w"), indent=2)',
        'cols=["complex","n_hbonds","n_hydrophobic","n_pistacking","n_pication","n_saltbridges","total_interactions"]',
        'lines=[",".join(cols)]',
        'for name in ("1eve","1h2t","1vsn"):',
        '    r=out[name]; lines.append("%s,%d,%d,%d,%d,%d,%d" % (name,r["n_hbonds"],r["n_hydrophobic"],r["n_pistacking"],r["n_pication"],r["n_saltbridges"],r["total_interactions"]))',
        'open(OUT+"/interaction_counts.csv","w").write(chr(10).join(lines)+chr(10))',
    ]
    await session.write_file('/tmp/solve_plip.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_plip.py > /tmp/plip_solve.log 2>&1', check=False)
    for pdb, resn in (('1eve', 'E20'), ('1h2t', 'GDP'), ('1vsn', 'NFT')):
        pml = [
            f'load {IN_DIR}/{pdb}.pdb, complex_{pdb}',
            'hide everything',
            'show cartoon, polymer.protein',
            f'show sticks, resn {resn}',
            f'color yellow, resn {resn}',
            'color grey80, polymer.protein',
            'set bg_rgb, white',
            f'orient resn {resn}',
            f'zoom resn {resn}, 6',
            f'png {OUT_DIR}/complex_{pdb}.png, width=1200, height=900, dpi=150, ray=1',
            f'save {OUT_DIR}/complex_{pdb}.pse',
        ]
        await session.write_file(f'/tmp/solve_{pdb}.pml', '\n'.join(pml) + '\n')
        await session.run_command(f'pymol -cq /tmp/solve_{pdb}.pml > /tmp/pymol_{pdb}.log 2>&1', check=False)
    rows = [['complex', 'n_hbonds', 'n_hydrophobic', 'n_pistacking', 'n_pication', 'n_saltbridges', 'total_interactions']]
    for name in ('1eve', '1h2t', '1vsn'):
        r = e[name]
        rows.append([name, r['n_hbonds'], r['n_hydrophobic'], r['n_pistacking'], r['n_pication'], r['n_saltbridges'], r['total_interactions']])
    await session.write_bytes(f'{OUT_DIR}/interaction_dashboard.ods', build_ods({'Interactions': rows}, chart=True))
    paras = [
        'PLIP Literature-Validated Protein-Ligand Interaction Report',
        '1EVE: pi-stacking Trp84/Trp279, pi-cation Phe330; total interactions %d.' % e['1eve']['total_interactions'],
        '1H2T: pi-stacking Tyr20/Tyr43, hydrogen bond Arg112, salt bridge Asp116; total interactions %d.' % e['1h2t']['total_interactions'],
        '1VSN: hydrogen bond Gly66; total interactions %d.' % e['1vsn']['total_interactions'],
    ]
    await session.write_bytes(f'{OUT_DIR}/interaction_report.odt', build_odt(paras))

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    async def _bytes(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_bytes(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    j = await _read('plip_interactions.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for cname, exp in e.items():
                gv = g.get(cname) or {}
                for k, v in exp.items():
                    total += 1
                    if k not in gv: continue
                    ok = False
                    try:
                        if isinstance(v, list): ok = ([int(x) for x in gv[k]] == v)
                        elif isinstance(v, int): ok = int(gv[k]) == v
                        else: ok = str(gv[k]).strip() == str(v)
                    except Exception:
                        pass
                    if ok: passed += 1
            score += 0.50 * passed / total if total else 0.0
        except Exception:
            pass
    txt = await _read('interaction_counts.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            exp_rows = [{'complex': n, 'n_hbonds': e[n]['n_hbonds'], 'n_hydrophobic': e[n]['n_hydrophobic'], 'n_pistacking': e[n]['n_pistacking'], 'n_pication': e[n]['n_pication'], 'n_saltbridges': e[n]['n_saltbridges'], 'total_interactions': e[n]['total_interactions']} for n in ('1eve', '1h2t', '1vsn')]
            if [r.get('complex') for r in rows] == ['1eve', '1h2t', '1vsn'] and all(all(int(float(g[k])) == r[k] for k in ('n_hbonds', 'n_hydrophobic', 'n_pistacking', 'n_pication', 'n_saltbridges', 'total_interactions')) for g, r in zip(rows, exp_rows)):
                score += 0.15
        except Exception:
            pass
    ods = await _bytes('interaction_dashboard.ods')
    if ods:
        try:
            if ods_has_chart(ods):
                score += 0.06
            body = zip_text(ods) or ''
            if '1eve' in body.lower() and '1h2t' in body.lower():
                score += 0.04
        except Exception:
            pass
    odt = await _bytes('interaction_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            if body:
                checks = [84, 279, 330, 20, 43, 112, 116, 66]
                ok = sum(1 for v in checks if has_number_close(body, float(v), 0.0))
                score += 0.10 * ok / len(checks)
        except Exception:
            pass
    fig_ok = 0
    for pdb in ('1eve', '1h2t', '1vsn'):
        png = await _bytes(f'complex_{pdb}.png')
        if png:
            try:
                info = png_info(png)
                if info and info[0] >= 1200 and info[1] >= 900 and len(png) >= 12000:
                    fig_ok += 1
            except Exception:
                pass
        pse = await _bytes(f'complex_{pdb}.pse')
        if pse:
            try:
                if len(pse) >= 30000 and (pse.startswith(b'}q') or pse.startswith(b'\x80')) and (b'ATOM' in pse or pdb.encode() in pse.lower()):
                    fig_ok += 1
            except Exception:
                pass
    score += 0.15 * fig_ok / 6
    return [round(score, 3)]