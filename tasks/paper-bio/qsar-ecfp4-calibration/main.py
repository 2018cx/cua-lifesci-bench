"""Complex paper-grounded task: ECFP4 calibrated QSAR workflow (Beyond the Score notebook) on AChE."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.desktop_image import desktop_image  # noqa: E402
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import build_ods, build_odt, ods_has_chart, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = desktop_image()

DESCRIPTION = (
    "你是一名计算药物发现研究员。请按论文代码（Tomarchio et al., Beyond the Score 的 process_pipeline.ipynb）实现 AChE 的 ECFP4 + RandomForest 校准 QSAR 流程，并用 **LibreOffice Calc/Writer** 产出图表和报告。\n"
    "输入（/home/cua/data/）：train_metadata.csv（3418 个化合物的 smiles,pchembl,label）与 test_metadata.csv（907 个化合物）。\n\n"
    "确定性方法：\n"
    "1. 用 RDKit 生成 ECFP4 指纹：Morgan fingerprint radius=2, nBits=2048, useChirality=True；丢弃无法解析的 SMILES（本数据应全部有效）。\n"
    "2. 基础模型 RandomForestClassifier(n_estimators=500, max_features=\"sqrt\", class_weight=\"balanced\", random_state=42, n_jobs=-1)，外层 CalibratedClassifierCV(base_rf, method=\"sigmoid\", cv=5)，在全部 train_metadata 上拟合，并预测 test_metadata 的正类概率。\n"
    "3. 计算指标：ROC-AUC、PR-AUC（precision_recall_curve 的 AUC）、Brier、EF1%/EF5%（按概率降序取前 max(1,int(N*k)) 个，EF=(top positives/top N)/(total positives/N)），以及在阈值 0.5/0.7 下的 Precision/Recall/F1/MCC（键名如 Precision@50%、MCC@70%）。\n"
    "4. Bootstrap 100 次：i=0..99，用 sklearn.utils.resample(np.arange(N_test), replace=True, random_state=42+i) 有放回抽样，对每个指标计算 Test_Score、Boot_Mean、CI_Lower(2.5%)、CI_Upper(97.5%)。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- qsar_metrics.json：字段 n_train_valid, n_test_valid, n_train_active, n_test_active, metrics（包含上述 13 个指标键）。\n"
    "- test_predictions.csv：列 smiles,label,probability，907 行，保持 test_metadata 顺序；probability 保留 6 位小数。\n"
    "- qsar_bootstrap.csv：列 Metric,Test_Score,Boot_Mean,CI_Lower,CI_Upper，13 行，按 metrics 键顺序。\n"
    "- qsar_dashboard.ods：Calc 中包含测试集指标汇总表并插入柱状图（必须含图表对象）。\n"
    "- qsar_report.odt：Writer 报告，须写出 ROC-AUC、PR-AUC、EF1%、MCC@50% 与训练/测试样本数。\n"
    "所有交付物写到 /home/cua/out/。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='qsar-ecfp4-calibration', description=DESCRIPTION,
                    metadata={'software': 'RDKit + scikit-learn + LibreOffice Calc/Writer', 'workflow': 'T1,P1', 'domain': 'paper-bio', 'source_repo': 'elisabettatomarchio/beyond-the-score-vs-benchmark'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('train_metadata.csv', 'test_metadata.csv'):
        await session.write_file(f'{IN_DIR}/{n}', (ASSETS / n).read_text(encoding='utf-8'))

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json, csv, numpy as np, pandas as pd',
        'from rdkit import Chem, DataStructs',
        'from rdkit.Chem import AllChem',
        'from sklearn.ensemble import RandomForestClassifier',
        'from sklearn.calibration import CalibratedClassifierCV',
        'from sklearn.metrics import roc_curve, auc, precision_recall_curve, brier_score_loss, precision_score, recall_score, f1_score, matthews_corrcoef',
        'from sklearn.utils import resample',
        f'IN="{IN_DIR}"; OUT="{OUT_DIR}"',
        'def ecfp4(smi):',
        '    mol = Chem.MolFromSmiles(str(smi).strip(), sanitize=True)',
        '    if mol is None: return None',
        '    fp = AllChem.GetMorganFingerprintAsBitVect(mol, radius=2, nBits=2048, useChirality=True)',
        '    arr = np.zeros((2048,), dtype=np.int8); DataStructs.ConvertToNumpyArray(fp, arr); return arr',
        'def featurize(df):',
        '    fps=[]; valid=[]',
        '    for i,s in enumerate(df["smiles"]):',
        '        fp=ecfp4(s)',
        '        if fp is not None: fps.append(fp); valid.append(i)',
        '    return np.vstack(fps).astype(np.int8), df.iloc[valid].reset_index(drop=True)',
        'def ef(y_true, y_score, k):',
        '    n=max(1,int(len(y_true)*k)); idx=np.argsort(y_score)[::-1][:n]; tp=y_true.sum()',
        '    return float((y_true[idx].sum()/n)/(tp/len(y_true))) if tp>0 else 0.0',
        'def compute_metrics(y_true, y_score):',
        '    fpr,tpr,_=roc_curve(y_true,y_score); prec,rec,_=precision_recall_curve(y_true,y_score)',
        '    res={"ROC-AUC":float(auc(fpr,tpr)),"PR-AUC":float(auc(rec,prec)),"Brier":float(brier_score_loss(y_true,y_score)),"EF1%":ef(y_true,y_score,0.01),"EF5%":ef(y_true,y_score,0.05)}',
        '    for th in [0.5,0.7]:',
        '        yp=(y_score>=th).astype(int); suf="@%d%%" % int(th*100)',
        '        res["Precision"+suf]=float(precision_score(y_true,yp,zero_division=0)); res["Recall"+suf]=float(recall_score(y_true,yp,zero_division=0)); res["F1"+suf]=float(f1_score(y_true,yp,zero_division=0)); res["MCC"+suf]=float(matthews_corrcoef(y_true,yp))',
        '    return res',
        'train_df=pd.read_csv(IN+"/train_metadata.csv"); test_df=pd.read_csv(IN+"/test_metadata.csv")',
        'X_train,tr=featurize(train_df); y_train=tr["label"].values.astype(int)',
        'X_test,te=featurize(test_df); y_test=te["label"].values.astype(int)',
        'base_rf=RandomForestClassifier(n_estimators=500,max_features="sqrt",class_weight="balanced",random_state=42,n_jobs=-1)',
        'model=CalibratedClassifierCV(base_rf,method="sigmoid",cv=5); model.fit(X_train,y_train)',
        'score=model.predict_proba(X_test)[:,1]; metrics=compute_metrics(y_test,score)',
        'boot={k:[] for k in metrics}',
        'for i in range(100):',
        '    idx=resample(np.arange(len(y_test)),replace=True,random_state=42+i)',
        '    bm=compute_metrics(y_test[idx],score[idx])',
        '    for k in bm: boot[k].append(bm[k])',
        'boot_rows=[]',
        'for k,vals in boot.items():',
        '    arr=np.sort(vals)',
        '    boot_rows.append({"Metric":k,"Test_Score":round(metrics[k],6),"Boot_Mean":round(float(np.mean(vals)),6),"CI_Lower":round(float(np.percentile(arr,2.5)),6),"CI_Upper":round(float(np.percentile(arr,97.5)),6)})',
        'out={"n_train_valid":int(len(tr)),"n_test_valid":int(len(te)),"n_train_active":int(y_train.sum()),"n_test_active":int(y_test.sum()),"metrics":{k:round(v,6) for k,v in metrics.items()}}',
        'json.dump(out,open(OUT+"/qsar_metrics.json","w"),indent=2)',
        'with open(OUT+"/test_predictions.csv","w",newline="") as f:',
        '    w=csv.writer(f); w.writerow(["smiles","label","probability"])',
        '    for s,l,p in zip(te["smiles"],y_test,score): w.writerow([s,int(l),round(float(p),6)])',
        'with open(OUT+"/qsar_bootstrap.csv","w",newline="") as f:',
        '    w=csv.DictWriter(f,fieldnames=["Metric","Test_Score","Boot_Mean","CI_Lower","CI_Upper"]); w.writeheader(); w.writerows(boot_rows)',
    ]
    await session.write_file('/tmp/solve_qsar.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_qsar.py > /tmp/qsar_solve.log 2>&1', check=False)
    m = e['metrics']; nrows = [['metric', 'value']] + [[k, v] for k, v in e['metrics'].items()]
    nrows = [['metric', 'value']] + [[k, m[k]] for k in m]
    await session.write_bytes(f'{OUT_DIR}/qsar_dashboard.ods', build_ods({'Metrics': nrows}, chart=True))
    paras = [
        'ECFP4 Calibrated QSAR Report (AChE)',
        'Train/test valid compounds: %d / %d; actives: %d / %d.' % (e['n_train_valid'], e['n_test_valid'], e['n_train_active'], e['n_test_active']),
        'ROC-AUC: %.6f; PR-AUC: %.6f; EF1%%: %.6f; MCC@50%%: %.6f.' % (m['ROC-AUC'], m['PR-AUC'], m['EF1%'], m['MCC@50%']),
    ]
    await session.write_bytes(f'{OUT_DIR}/qsar_report.odt', build_odt(paras))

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
    j = await _read('qsar_metrics.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k in ('n_train_valid', 'n_test_valid', 'n_train_active', 'n_test_active'):
                total += 1
                if int(g.get(k, -1)) == e[k]: passed += 1
            gm = g.get('metrics') or {}
            for k, v in e['metrics'].items():
                total += 1
                if k in gm and abs(float(gm[k]) - v) <= max(0.01 * abs(v), 0.005): passed += 1
            score += 0.35 * passed / total if total else 0.0
        except Exception:
            pass
    txt = await _read('test_predictions.csv')
    if txt:
        try:
            rows = parse_csv(txt); exp = e['predictions']
            if len(rows) == len(exp):
                score += 0.08
                ok = sum(1 for g, r in zip(rows, exp) if str(g.get('smiles')).strip() == r['smiles'].strip() and int(float(g.get('label'))) == r['label'] and abs(float(g.get('probability', -9)) - r['probability']) <= 0.02)
                score += 0.17 * ok / len(exp)
        except Exception:
            pass
    txt = await _read('qsar_bootstrap.csv')
    if txt:
        try:
            rows = parse_csv(txt); exp = e['bootstrap']
            if [r.get('Metric') for r in rows] == [r['Metric'] for r in exp]:
                score += 0.05
                ok = sum(1 for g, r in zip(rows, exp) if abs(float(g['Test_Score']) - r['Test_Score']) <= max(0.01 * abs(r['Test_Score']), 0.005) and abs(float(g['Boot_Mean']) - r['Boot_Mean']) <= max(0.01 * abs(r['Boot_Mean']), 0.005) and abs(float(g['CI_Lower']) - r['CI_Lower']) <= 0.02 and abs(float(g['CI_Upper']) - r['CI_Upper']) <= 0.02)
                score += 0.15 * ok / len(exp)
        except Exception:
            pass
    ods = await _bytes('qsar_dashboard.ods')
    if ods:
        try:
            if ods_has_chart(ods): score += 0.06
            body = zip_text(ods) or ''
            if 'ROC-AUC' in body: score += 0.04
        except Exception:
            pass
    odt = await _bytes('qsar_report.odt')
    if odt:
        try:
            body = zip_text(odt) or ''
            checks = 0
            if has_number_close(body, e['metrics']['ROC-AUC'], 0.01): checks += 1
            if has_number_close(body, e['metrics']['PR-AUC'], 0.01): checks += 1
            if has_number_close(body, e['metrics']['EF1%'], 0.05): checks += 1
            if has_number_close(body, e['metrics']['MCC@50%'], 0.02): checks += 1
            score += 0.10 * checks / 4
        except Exception:
            pass
    return [round(score, 3)]