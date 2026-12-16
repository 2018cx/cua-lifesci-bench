"""Complex paper-grounded task: PLIP non-covalent interaction analysis for 3PXF/1P5E/2W0S."""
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

CASES = [('3pxf_305','3pxf.pdb','2AN:A:305'),('3pxf_304','3pxf.pdb','2AN:A:304'),('1p5e','1p5e.pdb','TBS:A:301'),('2w0s','2w0s.pdb','BVP:B:1207')]

DESCRIPTION = (
    "你是一名计算结构药理研究员。使用镜像预装的 **PLIP 3.0.1**（pharmai/plip）分析 3pxf、1p5e、2w0s 三个晶体结构中的四个指定结合位点，提取氢键、盐桥、π-stacking、卤键、水桥、疏水接触，并用 **PyMOL / LibreOffice Calc / Writer** 产出图表与报告。\n"
    "输入（/home/cua/data/）：3pxf.pdb（CDK2-ANS，含两个配体位点）、1p5e.pdb（CDK2-TBS）、2w0s.pdb（TDP 复合物）。\n\n"
    "指定结合位点：3pxf -> 2AN:A:305 与 2AN:A:304；1p5e -> TBS:A:301；2w0s -> BVP:B:1207。\n"
    "任务：\n"
    "1. 对每个结合位点用 PLIP 统计：氢键（hbonds_pdon ∪ hbonds_ldon）、盐桥（saltbridge_pneg ∪ saltbridge_lneg）、π-stacking、卤键（halogen_bonds）、水桥（water_bridges）、疏水接触（hydrophobic_contacts），并输出去重升序残基号列表。\n"
    "2. 写出 /home/cua/out/plip_interactions.json：顶层键 3pxf_305,3pxf_304,1p5e,2w0s；每个含 binding_site、n_hbonds、hbond_residues、n_saltbridges、saltbridge_residues、n_pistacking、pistacking_residues、n_halogen、halogen_residues、n_waterbridges、waterbridge_residues、n_hydrophobic、hydrophobic_residues、total_interactions。\n"
    "3. 写出 /home/cua/out/interaction_counts.csv：列 complex,n_hbonds,n_saltbridges,n_pistacking,n_halogen,n_waterbridges,n_hydrophobic,total_interactions；四行依次 3pxf_305,3pxf_304,1p5e,2w0s。\n"
    "4. 对 3pxf、1p5e、2w0s 分别用 PyMOL 输出 complex_<pdb>.png（至少 1200x900，蛋白 cartoon + 配体 sticks，白底）与 complex_<pdb>.pse 会话文件。\n"
    "5. 在 Calc 中制作 /home/cua/out/interaction_dashboard.ods：整理四个位点各类相互作用计数并插入柱状图（必须含图表对象）。\n"
    "6. 在 Writer 中撰写 /home/cua/out/interaction_report.odt：写出文献验证关键残基（3pxf_305 氢键 Asp145/Phe146、盐桥 Lys33；3pxf_304 盐桥 Lys56/His71；1p5e 卤键 Ile10/Leu83；2w0s 卤键 Asn65、π-stacking Phe68、盐桥 Arg41/Arg93、氢键 Arg72/Tyr101）。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='plip-halogen-interactions', description=DESCRIPTION,
                    metadata={'software': 'PLIP + PyMOL + LibreOffice Calc/Writer', 'workflow': 'D1,T6', 'domain': 'paper-bio', 'source_repo': 'pharmai/plip'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('3pxf.pdb', '1p5e.pdb', '2w0s.pdb'):
        await session.write_bytes(f'{IN_DIR}/{n}', (ASSETS / n).read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json',
        'from plip.structure.preparation import PDBComplex',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'cases=[("3pxf_305","3pxf.pdb","2AN:A:305"),("3pxf_304","3pxf.pdb","2AN:A:304"),("1p5e","1p5e.pdb","TBS:A:301"),("2w0s","2w0s.pdb","BVP:B:1207")]',
        'complexes={}; out={}',
        'def uniq(items): return sorted({int(x.resnr) for x in items})',
        'for key,pdb,bsid in cases:',
        '    if pdb not in complexes:',
        '        c=PDBComplex(); c.load_pdb(IN+"/"+pdb); complexes[pdb]=c',
        '    c=complexes[pdb]',
        '    for lig in c.ligands:',
        '        if ":".join([lig.hetid,lig.chain,str(lig.position)])==bsid: c.characterize_complex(lig)',
        '    s=c.interaction_sets[bsid]',
        '    hb=list(getattr(s,"hbonds_pdon",[]))+list(getattr(s,"hbonds_ldon",[]))',
        '    sb=list(getattr(s,"saltbridge_pneg",[]))+list(getattr(s,"saltbridge_lneg",[]))',
        '    ps=list(getattr(s,"pistacking",[])); hy=list(getattr(s,"hydrophobic_contacts",[])); hg=list(getattr(s,"halogen_bonds",[])); wb=list(getattr(s,"water_bridges",[]))',
        '    out[key]={"binding_site":bsid,"n_hbonds":len(hb),"hbond_residues":uniq(hb),"n_saltbridges":len(sb),"saltbridge_residues":uniq(sb),"n_pistacking":len(ps),"pistacking_residues":uniq(ps),"n_halogen":len(hg),"halogen_residues":uniq(hg),"n_waterbridges":len(wb),"waterbridge_residues":uniq(wb),"n_hydrophobic":len(hy),"hydrophobic_residues":uniq(hy),"total_interactions":len(hb)+len(sb)+len(ps)+len(hy)+len(hg)+len(wb)}',
        'json.dump(out, open(OUT+"/plip_interactions.json","w"), indent=2)',
        'cols=["complex","n_hbonds","n_saltbridges","n_pistacking","n_halogen","n_waterbridges","n_hydrophobic","total_interactions"]',
        'lines=[",".join(cols)]',
        'for k in ("3pxf_305","3pxf_304","1p5e","2w0s"):',
        '    r=out[k]; lines.append("%s,%d,%d,%d,%d,%d,%d,%d" % (k,r["n_hbonds"],r["n_saltbridges"],r["n_pistacking"],r["n_halogen"],r["n_waterbridges"],r["n_hydrophobic"],r["total_interactions"]))',
        'open(OUT+"/interaction_counts.csv","w").write(chr(10).join(lines)+chr(10))',
    ]
    await session.write_file('/tmp/solve_plip2.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_plip2.py > /tmp/plip2_solve.log 2>&1', check=False)
    for pdb, resn in (('3pxf', '2AN'), ('1p5e', 'TBS'), ('2w0s', 'BVP')):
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
    rows = [['complex', 'n_hbonds', 'n_saltbridges', 'n_pistacking', 'n_halogen', 'n_waterbridges', 'n_hydrophobic', 'total_interactions']]
    for k in ('3pxf_305', '3pxf_304', '1p5e', '2w0s'):
        r = e[k]
        rows.append([k, r['n_hbonds'], r['n_saltbridges'], r['n_pistacking'], r['n_halogen'], r['n_waterbridges'], r['n_hydrophobic'], r['total_interactions']])
    await session.write_bytes(f'{OUT_DIR}/interaction_dashboard.ods', build_ods({'Interactions': rows}, chart=True))
    paras = [
        'PLIP Halogen/Water-Bridge Interaction Report',
        '3PXF site 305: hbonds Asp145/Phe146, salt bridge Lys33, total interactions %d.' % e['3pxf_305']['total_interactions'],
        '3PXF site 304: salt bridges Lys56/His71, hydrophobic Ile52/Leu76.',
        '1P5E: halogen bonds Ile10/Leu83 (total %d).' % e['1p5e']['total_interactions'],
        '2W0S: halogen bond Asn65, pi-stacking Phe68, salt bridges Arg41/Arg93, hbonds Arg72/Tyr101.',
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
            rows = parse_csv(txt); keys = ['n_hbonds', 'n_saltbridges', 'n_pistacking', 'n_halogen', 'n_waterbridges', 'n_hydrophobic', 'total_interactions']
            if [r.get('complex') for r in rows] == ['3pxf_305', '3pxf_304', '1p5e', '2w0s'] and all(all(int(float(g[k])) == e[n][k] for k in keys) for g, n in zip(rows, ['3pxf_305', '3pxf_304', '1p5e', '2w0s'])):
                score += 0.15
        except Exception:
            pass
    ods = await _bytes('interaction_dashboard.ods')
    if ods:
        try:
            if ods_has_chart(ods): score += 0.06
            body = zip_text(ods) or ''
            if '3pxf_305' in body and '2w0s' in body: score += 0.04
        except Exception:
            pass
    odt = await _bytes('interaction_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            if body:
                checks = [145, 146, 33, 56, 71, 10, 83, 65, 68, 41, 93, 72, 101]
                ok = sum(1 for v in checks if has_number_close(body, float(v), 0.0))
                score += 0.10 * ok / len(checks)
        except Exception:
            pass
    fig_ok = 0
    for pdb in ('3pxf', '1p5e', '2w0s'):
        png = await _bytes(f'complex_{pdb}.png')
        if png:
            try:
                info = png_info(png)
                if info and info[0] >= 1200 and info[1] >= 900 and len(png) >= 12000: fig_ok += 1
            except Exception:
                pass
        pse = await _bytes(f'complex_{pdb}.pse')
        if pse:
            try:
                if len(pse) >= 30000 and (pse.startswith(b'}q') or pse.startswith(b'\x80')) and (b'ATOM' in pse or pdb.encode() in pse.lower()): fig_ok += 1
            except Exception:
                pass
    score += 0.15 * fig_ok / 6
    return [round(score, 3)]