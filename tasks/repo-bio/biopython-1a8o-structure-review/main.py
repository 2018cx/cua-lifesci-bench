"""Repo-grounded task: analyze Biopython test structure 1A8O with Bio.PDB + PyMOL."""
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
    "你是一名结构生物学研究员，使用 **PyMOL 图形界面** 与 Python（镜像预装 Biopython 1.88，数据来自 biopython/biopython 仓库 Tests/PDB/1A8O.pdb）完成 1A8O 结构的质控与可视化。\n"
    "输入：/home/cua/data/1A8O.pdb（HIV 衣壳蛋白 C 端结构域模型，单链 A，含 4 个 MSE 硒代甲硫氨酸与 88 个水分子）。\n\n"
    "任务步骤：\n"
    "1. 用 Python/Biopython 解析 1A8O.pdb，写出 /home/cua/out/structure_summary.json，字段：pdb_id(\"1A8O\"), n_models, chain_ids(数组), n_residues_total(含水的全部残基), n_protein_residues(非水残基，含 MSE), n_water_residues(HOH 数), n_mse_residues(MSE 数), n_atoms(全部原子数), sequence(用 PPBuilder 生成，MSE 记作 M 的 70 aa 单字母序列), sequence_length, min_resseq, max_resseq, first_atom_name, first_atom_resname, first_atom_resnum, first_atom_bfactor, mean_bfactor_protein(仅蛋白原子平均 B 因子)。\n"
    "2. 写出 /home/cua/out/residue_table.csv：列 chain,resnum,resname,n_atoms,ca_x,ca_y,ca_z,mean_bfactor；仅蛋白残基（含 MSE、不含 HOH），按 resnum 升序；CA 坐标保留 3 位小数，平均 B 因子保留 2 位小数。\n"
    "3. 在 PyMOL 中打开 1A8O.pdb，隐藏水分子，蛋白以 cartoon 显示，将 MSE 残基以橙色 sticks 高亮，设置白色背景，输出至少 1200x900 的 PNG 到 /home/cua/out/structure.png。\n"
    "4. 保存 PyMOL 会话文件到 /home/cua/out/structure.pse（必须包含 1A8O 结构）。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='biopython-1a8o-structure-review', description=DESCRIPTION,
                    metadata={'software': 'PyMOL + Biopython', 'workflow': 'D1,D6', 'domain': 'repo-bio', 'source_repo': 'biopython/biopython'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/1A8O.pdb', (ASSETS / '1A8O.pdb').read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json',
        'from Bio.PDB import PDBParser, PPBuilder',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        's = PDBParser(QUIET=True).get_structure("x", IN + "/1A8O.pdb")',
        'model = s[0]',
        'atoms = list(model.get_atoms())',
        'allres = list(model.get_residues())',
        'protein = [r for r in allres if r.id[0] == " " or r.get_resname() == "MSE"]',
        'water = [r for r in allres if r.get_resname() == "HOH"]',
        'mse = [r for r in allres if r.get_resname() == "MSE"]',
        'pp = PPBuilder().build_peptides(model, False)',
        'seq = str(pp[0].get_sequence())',
        'table = []',
        'for r in protein:',
        '    ca = r["CA"]',
        '    bf = [a.get_bfactor() for a in r.get_atoms()]',
        '    table.append({"chain": r.get_parent().id, "resnum": int(r.id[1]), "resname": r.get_resname(), "n_atoms": len(list(r.get_atoms())), "ca_x": round(float(ca.coord[0]), 3), "ca_y": round(float(ca.coord[1]), 3), "ca_z": round(float(ca.coord[2]), 3), "mean_bfactor": round(float(sum(bf)/len(bf)), 2)})',
        'table.sort(key=lambda x: x["resnum"])',
        'first = atoms[0]',
        'patoms = [a for r in protein for a in r.get_atoms()]',
        'summary = {"pdb_id": "1A8O", "n_models": 1, "chain_ids": [c.id for c in model], "n_residues_total": len(allres), "n_protein_residues": len(protein), "n_water_residues": len(water), "n_mse_residues": len(mse), "n_atoms": len(atoms), "sequence": seq, "sequence_length": len(seq), "min_resseq": table[0]["resnum"], "max_resseq": table[-1]["resnum"], "first_atom_name": first.get_name(), "first_atom_resname": first.get_parent().get_resname(), "first_atom_resnum": int(first.get_parent().get_id()[1]), "first_atom_bfactor": round(float(first.get_bfactor()), 2), "mean_bfactor_protein": round(sum(float(a.get_bfactor()) for a in patoms)/len(patoms), 2)}',
        'json.dump(summary, open(OUT + "/structure_summary.json", "w"), indent=2)',
        'cols = ["chain","resnum","resname","n_atoms","ca_x","ca_y","ca_z","mean_bfactor"]',
        'lines = [",".join(cols)]',
        'for r in table:',
        '    lines.append("%s,%d,%s,%d,%.3f,%.3f,%.3f,%.2f" % (r["chain"], r["resnum"], r["resname"], r["n_atoms"], r["ca_x"], r["ca_y"], r["ca_z"], r["mean_bfactor"]))',
        'open(OUT + "/residue_table.csv", "w").write(chr(10).join(lines) + chr(10))',
    ]
    await session.write_file('/tmp/solve_struct.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_struct.py > /tmp/struct_solve.log 2>&1', check=False)
    pml = [
        f'load {IN_DIR}/1A8O.pdb, capsid',
        'hide everything',
        'show cartoon, polymer.protein',
        'color grey80, polymer.protein',
        'show sticks, resn MSE',
        'color orange, resn MSE',
        'set bg_rgb, white',
        'orient polymer.protein',
        'zoom polymer.protein, 2',
        f'png {OUT_DIR}/structure.png, width=1200, height=900, dpi=150, ray=1',
        f'save {OUT_DIR}/structure.pse',
    ]
    await session.write_file('/tmp/solve_structure.pml', '\n'.join(pml) + '\n')
    await session.run_command('pymol -cq /tmp/solve_structure.pml > /tmp/pymol_struct.log 2>&1', check=False)

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); exp_s = e['summary']; exp_rows = e['residues']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    j = await _read('structure_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in exp_s.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                try:
                    if isinstance(v, int) and not isinstance(v, bool): ok = (int(gv) == v)
                    elif isinstance(v, float): ok = (abs(float(gv) - v) <= max(0.01 * abs(v), 0.01))
                    elif isinstance(v, list): ok = ([str(x) for x in gv] == [str(x) for x in v])
                    else: ok = (str(gv).strip() == str(v))
                    if ok: passed += 1
                except Exception:
                    pass
            score += 0.35 * passed / total if total else 0.0
        except Exception:
            pass
    txt = await _read('residue_table.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            if len(rows) == len(exp_rows):
                score += 0.06
                ok = 0
                for g, r in zip(rows, exp_rows):
                    try:
                        good = (str(g.get('chain', '')).strip() == r['chain'] and int(float(g.get('resnum', -1))) == r['resnum'] and str(g.get('resname', '')).strip().upper() == r['resname'] and abs(float(g['ca_x']) - r['ca_x']) <= 0.1 and abs(float(g['ca_y']) - r['ca_y']) <= 0.1 and abs(float(g['ca_z']) - r['ca_z']) <= 0.1 and abs(float(g['mean_bfactor']) - r['mean_bfactor']) <= 0.1 and int(float(g.get('n_atoms', -1))) == r['n_atoms'])
                        if good: ok += 1
                    except Exception:
                        pass
                score += 0.24 * ok / len(exp_rows)
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/structure.png'):
            b = await session.read_bytes(f'{OUT_DIR}/structure.png')
            info = png_info(b)
            if info and info[0] >= 1200 and info[1] >= 900 and len(b) >= 15000:
                score += 0.15
            elif info and info[0] >= 600 and len(b) >= 8000:
                score += 0.07
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/structure.pse'):
            b = await session.read_bytes(f'{OUT_DIR}/structure.pse')
            if len(b) >= 30000 and (b.startswith(b'}q') or b.startswith(b'\x80')) and (b'ATOM' in b or b'MSE' in b or b'1A8O' in b):
                score += 0.20
    except Exception:
        pass
    return [round(score, 3)]