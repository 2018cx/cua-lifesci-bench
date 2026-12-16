"""Complex paper-grounded task: AutoDock Vina redocking of TBS into AChE (1P5E) + RDKit RMSD + PLIP + PyMOL."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.desktop_image import desktop_image  # noqa: E402
from runners.gui_viz_lib import png_info, build_ods, build_odt, ods_has_chart, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = desktop_image()

DESCRIPTION = (
    "你是一名计算机辅助药物设计研究员。基于 1P5E 晶体结构，把 TBS（配体 TBS）从晶体坐标提取后，用 **AutoDock Vina** 重对接回 AChE（chain A），用 RDKit CalcRMS 计算结合位点内（不做叠合）对称校正 RMSD，用 **PLIP** 分析对接 pose 的相互作用，并用 **PyMOL/Calc/Writer** 产出图与报告。\n"
    "输入：/home/cua/data/1p5e.pdb。\n\n"
    "确定性流程：\n"
    "1. 从 1p5e.pdb 提取 receptor = chain A 的 ATOM 记录；ligand = HETATM 中 resname TBS 的记录；盒子中心取 TBS 原子坐标均值（保留 3 位小数），盒子尺寸 22×22×22 Å。\n"
    "2. 用 obabel 准备 `obabel rec.pdb -O rec.pdbqt -xr` 与 `obabel lig.pdb -O lig.pdbqt -h`；运行 Vina：seed=42, exhaustiveness=8, num_modes=5, cpu=4, scoring=vina，其他参数使用上述中心/盒子尺寸；取结果中 5 个模式的 affinity 与最优模式。\n"
    "3. 取最优 pose（第一个 MODEL）转为 SDF，与晶体 TBS（去氢）用 RDKit `rdMolAlign.CalcRMS` 计算 heavy-atom RMSD；将最优 pose 作为 HETATM 配体（resname LIG, chain Z）与 receptor 合并为 docked_complex.pdb。\n"
    "4. 用 PLIP 分析 docked_complex.pdb 的配体相互作用，统计氢键（hbonds_pdon ∪ hbonds_ldon）、盐桥、π-stacking、π-cation、疏水接触的去重升序残基号列表，并计算 total_plip_interactions = 各列表原始相互作用条数之和（不是去重残基数）。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- docking_summary.json：字段 top_affinity, mode_affinities(5 个数组), rmsd_to_crystal, heavy_atoms, box_center(3 个数组), hbond_residues, saltbridge_residues, pistacking_residues, pication_residues, hydrophobic_residues, total_plip_interactions。\n"
    "- docked_complex.pdb：receptor ATOM + 对接配体 HETATM（LIG, chain Z）。\n"
    "- docking_dashboard.ods：Calc 中列出 5 个模式 affinity 并插入柱状图（必须含图表对象）。\n"
    "- docking_report.odt：Writer 报告，写出 top affinity、RMSD、卤键残基 10 与氢键残基 12。\n"
    "- docking_pose.png（至少 1200x900，蛋白 cartoon + docked ligand sticks，白底）与 docking.pse（PyMOL 会话，包含 docked_complex 结构）。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='vina-redock-1p5e-plip', description=DESCRIPTION,
                    metadata={'software': 'AutoDock Vina + RDKit + PLIP + PyMOL + LibreOffice', 'workflow': 'D1,T6', 'domain': 'paper-bio', 'source_repo': 'AutoDock-Vina / pharmai/plip'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/1p5e.pdb', (ASSETS / '1p5e.pdb').read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json, re, subprocess',
        'from rdkit import Chem',
        'from rdkit.Chem import rdMolAlign',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'lines=open(IN+"/1p5e.pdb").read().splitlines()',
        'rec=[l for l in lines if l.startswith("ATOM") and l[21]=="A"]',
        'lig=[l for l in lines if l.startswith("HETATM") and l[17:20].strip()=="TBS" and l[21]=="A" and l[22:26].strip()=="301"]',
        'open("/tmp/rec.pdb","w").write(chr(10).join(rec)+chr(10)+"END"+chr(10))',
        'open("/tmp/lig.pdb","w").write(chr(10).join(lig)+chr(10)+"END"+chr(10))',
        'xs=[float(l[30:38]) for l in lig]; ys=[float(l[38:46]) for l in lig]; zs=[float(l[46:54]) for l in lig]',
        'center=[round(sum(xs)/len(xs),3),round(sum(ys)/len(ys),3),round(sum(zs)/len(zs),3)]',
        'subprocess.run(["obabel","/tmp/rec.pdb","-O","/tmp/rec.pdbqt","-xr"],capture_output=True)',
        'subprocess.run(["obabel","/tmp/lig.pdb","-O","/tmp/lig.pdbqt","-h"],capture_output=True)',
        'cmd=["vina","--receptor","/tmp/rec.pdbqt","--ligand","/tmp/lig.pdbqt","--center_x",str(center[0]),"--center_y",str(center[1]),"--center_z",str(center[2]),"--size_x","22","--size_y","22","--size_z","22","--seed","42","--exhaustiveness","8","--num_modes","5","--cpu","4","--out","/tmp/docked.pdbqt"]',
        'p=subprocess.run(cmd,capture_output=True,text=True)',
        'modes=[]',
        'for line in p.stdout.splitlines():',
        '    m=re.match(r"\\s*(\\d+)\\s+(-?\\d+\\.\\d+)\\s+([0-9.]+)\\s+([0-9.]+)", line)',
        '    if m: modes.append(float(m.group(2)))',
        'txt=open("/tmp/docked.pdbqt").read().split("ENDMDL")[0]+"ENDMDL"+chr(10)',
        'open("/tmp/top.pdbqt","w").write(txt)',
        'subprocess.run(["obabel","/tmp/top.pdbqt","-O","/tmp/top.sdf"],capture_output=True)',
        'subprocess.run(["obabel","/tmp/lig.pdb","-O","/tmp/crystal.sdf"],capture_output=True)',
        'm1=Chem.MolFromMolFile("/tmp/crystal.sdf",removeHs=True); m2=Chem.MolFromMolFile("/tmp/top.sdf",removeHs=True)',
        'rms=float(rdMolAlign.CalcRMS(m2,m1))',
        'subprocess.run(["obabel","/tmp/top.pdbqt","-O","/tmp/top.pdb"],capture_output=True)',
        'top=[l for l in open("/tmp/top.pdb").read().splitlines() if l.startswith(("ATOM","HETATM"))]',
        'ligout=[]',
        'for l in top:',
        '    l="HETATM"+l[6:]; l=l[:17]+"LIG"+l[20:]; l=l[:21]+"Z"+l[22:]; ligout.append(l)',
        'complex_lines=rec+ligout',
        'open(OUT+"/docked_complex.pdb","w").write(chr(10).join(complex_lines)+chr(10)+"END"+chr(10))',
        'open("/tmp/complex.pdb","w").write(chr(10).join(complex_lines)+chr(10)+"END"+chr(10))',
        'from plip.structure.preparation import PDBComplex',
        'c=PDBComplex(); c.load_pdb("/tmp/complex.pdb")',
        'for l in c.ligands: c.characterize_complex(l)',
        's=list(c.interaction_sets.values())[0]',
        'uniq=lambda items: sorted({int(x.resnr) for x in items})',
        'hb=list(s.hbonds_pdon)+list(s.hbonds_ldon); sb=list(s.saltbridge_pneg)+list(s.saltbridge_lneg); pc=list(s.pication_paro)+list(s.pication_laro); ps=list(s.pistacking); hy=list(s.hydrophobic_contacts); hg=list(s.halogen_bonds)',
        'summary={"top_affinity":modes[0],"mode_affinities":modes,"rmsd_to_crystal":round(rms,3),"heavy_atoms":m1.GetNumAtoms(),"box_center":center,"hbond_residues":uniq(hb),"saltbridge_residues":uniq(sb),"pistacking_residues":uniq(ps),"pication_residues":uniq(pc),"hydrophobic_residues":uniq(hy),"halogen_residues":uniq(hg),"total_plip_interactions":len(hb)+len(sb)+len(pc)+len(ps)+len(hy)+len(hg)}',
        'json.dump(summary,open(OUT+"/docking_summary.json","w"),indent=2)',
    ]
    await session.write_file('/tmp/solve_dock.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_dock.py > /tmp/dock_solve.log 2>&1', check=False)
    pml = [
        f'load {OUT_DIR}/docked_complex.pdb, docked',
        'hide everything',
        'show cartoon, polymer.protein',
        'show sticks, resn LIG',
        'color yellow, resn LIG',
        'color grey80, polymer.protein',
        'set bg_rgb, white',
        'orient resn LIG',
        'zoom resn LIG, 6',
        f'png {OUT_DIR}/docking_pose.png, width=1200, height=900, dpi=150, ray=1',
        f'save {OUT_DIR}/docking.pse',
    ]
    await session.write_file('/tmp/solve_dock.pml', '\n'.join(pml) + '\n')
    await session.run_command('pymol -cq /tmp/solve_dock.pml > /tmp/pymol_dock.log 2>&1', check=False)
    rows = [['mode', 'affinity']] + [[i + 1, v] for i, v in enumerate(e['mode_affinities'])]
    await session.write_bytes(f'{OUT_DIR}/docking_dashboard.ods', build_ods({'Modes': rows}, chart=True))
    paras = [
        '1P5E Donepezil Redocking Report',
        'Top Vina affinity: %.4f kcal/mol; symmetry-corrected RMSD to crystal: %.4f A.' % (e['top_affinity'], e['rmsd_to_crystal']),
        'PLIP residues: halogen bond residue 10, hydrogen bond residue 12.',
    ]
    await session.write_bytes(f'{OUT_DIR}/docking_report.odt', build_odt(paras))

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
    j = await _read('docking_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in e.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                ok = False
                try:
                    if isinstance(v, list): ok = len(gv) == len(v) and all(abs(float(a) - float(b)) <= max(0.02 * abs(float(b)), 0.05) for a, b in zip(gv, v))
                    elif isinstance(v, float): ok = abs(float(gv) - v) <= max(0.03 * abs(v), 0.05)
                    elif isinstance(v, int): ok = int(gv) == v
                    else: ok = str(gv).strip() == str(v)
                except Exception:
                    pass
                if ok: passed += 1
            score += 0.45 * passed / total if total else 0.0
        except Exception:
            pass
    pdb = await _read('docked_complex.pdb')
    if pdb:
        try:
            if 'ATOM' in pdb and 'HETATM' in pdb and 'LIG' in pdb and len(pdb.splitlines()) > 100:
                score += 0.10
        except Exception:
            pass
    ods = await _bytes('docking_dashboard.ods')
    if ods:
        try:
            if ods_has_chart(ods): score += 0.06
            body = zip_text(ods) or ''
            if 'affinity' in body.lower(): score += 0.04
        except Exception:
            pass
    odt = await _bytes('docking_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            if body:
                checks = 0
                if has_number_close(body, e['top_affinity'], 0.2): checks += 1
                if has_number_close(body, e['rmsd_to_crystal'], 0.05): checks += 1
                if has_number_close(body, 10.0, 0.0) and has_number_close(body, 12.0, 0.0): checks += 1
                score += 0.15 * checks / 3
        except Exception:
            pass
    png = await _bytes('docking_pose.png')
    if png:
        try:
            info = png_info(png)
            if info and info[0] >= 1200 and info[1] >= 900 and len(png) >= 12000: score += 0.10
        except Exception:
            pass
    pse = await _bytes('docking.pse')
    if pse:
        try:
            if len(pse) >= 30000 and (pse.startswith(b'}q') or pse.startswith(b'\x80')) and (b'ATOM' in pse or b'1P5E' in pse or b'docked' in pse): score += 0.10
        except Exception:
            pass
    return [round(score, 3)]