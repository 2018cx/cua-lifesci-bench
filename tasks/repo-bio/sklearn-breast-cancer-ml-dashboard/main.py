"""Repo-grounded task: breast-cancer classification dashboard from scikit-learn dataset."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import build_ods, ods_has_chart, zip_text  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.3'

DESCRIPTION = (
    "你是一名医学机器学习研究员，使用镜像预装的 scikit-learn 1.6.1 分析 scikit-learn 仓库自带的乳腺癌诊断数据集（breast_cancer.csv，569 例、30 个细胞核形态特征），并用 **LibreOffice Calc 图形界面** 制作结果仪表板。\n"
    "输入：/home/cua/data/breast_cancer.csv（scikit-learn 仓库 sklearn/datasets/data/breast_cancer.csv 原始文件；也可用 sklearn.datasets.load_breast_cancer(as_frame=True) 读取等价数据，target 0=malignant, 1=benign，特征名使用数据集自带列名）。\n\n"
    "请严格按以下流程建模（固定随机种子，禁止调参）：\n"
    "1. 按 target 分层划分：train_test_split(test_size=0.25, random_state=42, stratify=y)。\n"
    "2. 模型 A `logistic_regression`：Pipeline(StandardScaler, LogisticRegression(max_iter=5000, random_state=42))。\n"
    "3. 模型 B `random_forest`：RandomForestClassifier(n_estimators=200, random_state=42)。\n"
    "4. 在测试集计算 accuracy、precision、recall、f1（后三者用 weighted 平均）、roc_auc（predict_proba[:,1]）；保留 4 位小数。\n"
    "5. 特征重要性：按逻辑回归标准化后系数绝对值 |coef_[0]| 降序取前 10，同时给出对应随机森林 feature_importances_。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- model_metrics.csv：列 model,accuracy,precision,recall,f1,roc_auc，两行依次为 logistic_regression、random_forest。\n"
    "- feature_top10.csv：列 rank,feature,logistic_abs_coef,rf_importance（10 行，rank 从 1 开始）。\n"
    "- ml_summary.json：字段 n_samples, n_features, n_train, n_test, n_malignant(0 类数), n_benign(1 类数), best_model(先按 accuracy 再按 roc_auc 取最大), best_accuracy, best_roc_auc, top_feature_logistic, top_feature_rf, rf_top_importance。\n"
    "- ml_dashboard.ods：在 Calc 中建立 Metrics 与 TopFeatures 工作表并插入柱状图（如各模型 accuracy/roc_auc 或特征系数），必须包含图表对象。\n"
    "数值保留至少 4 位小数。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='sklearn-breast-cancer-ml-dashboard', description=DESCRIPTION,
                    metadata={'software': 'scikit-learn + LibreOffice Calc', 'workflow': 'P1,T8', 'domain': 'repo-bio', 'source_repo': 'scikit-learn/scikit-learn'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    await session.write_bytes(f'{IN_DIR}/breast_cancer.csv', (ASSETS / 'breast_cancer.csv').read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json, numpy as np',
        'from sklearn.datasets import load_breast_cancer',
        'from sklearn.model_selection import train_test_split',
        'from sklearn.preprocessing import StandardScaler',
        'from sklearn.pipeline import Pipeline',
        'from sklearn.linear_model import LogisticRegression',
        'from sklearn.ensemble import RandomForestClassifier',
        'from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score',
        f'OUT="{OUT_DIR}"',
        'd = load_breast_cancer(as_frame=True)',
        'X, y = d.data, d.target',
        'Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)',
        'models = {}',
        'pipe = Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=5000, random_state=42))])',
        'pipe.fit(Xtr, ytr); models["logistic_regression"] = pipe',
        'rf = RandomForestClassifier(n_estimators=200, random_state=42); rf.fit(Xtr, ytr); models["random_forest"] = rf',
        'metrics = []',
        'for name in ("logistic_regression", "random_forest"):',
        '    m = models[name]; pr = m.predict(Xte); pb = m.predict_proba(Xte)[:,1]',
        '    metrics.append({"model": name, "accuracy": round(float(accuracy_score(yte,pr)),4), "precision": round(float(precision_score(yte,pr,average="weighted")),4), "recall": round(float(recall_score(yte,pr,average="weighted")),4), "f1": round(float(f1_score(yte,pr,average="weighted")),4), "roc_auc": round(float(roc_auc_score(yte,pb)),4)})',
        'lf = models["logistic_regression"].named_steps["clf"]; coefs = np.abs(lf.coef_[0]); rfimp = models["random_forest"].feature_importances_',
        'features = list(X.columns); order = np.argsort(-coefs)',
        'top10 = [{"rank": i+1, "feature": features[idx], "logistic_abs_coef": round(float(coefs[idx]),4), "rf_importance": round(float(rfimp[idx]),4)} for i, idx in enumerate(order[:10])]',
        'best = max(metrics, key=lambda m: (m["accuracy"], m["roc_auc"]))',
        'summary = {"n_samples": int(len(X)), "n_features": int(X.shape[1]), "n_train": int(len(Xtr)), "n_test": int(len(Xte)), "n_malignant": int((y==0).sum()), "n_benign": int((y==1).sum()), "best_model": best["model"], "best_accuracy": best["accuracy"], "best_roc_auc": best["roc_auc"], "top_feature_logistic": top10[0]["feature"], "top_feature_rf": features[int(np.argmax(rfimp))], "rf_top_importance": round(float(rfimp.max()),4)}',
        'cols=["model","accuracy","precision","recall","f1","roc_auc"]',
        'lines=[",".join(cols)]',
        'for r in metrics: lines.append("%s,%.4f,%.4f,%.4f,%.4f,%.4f" % (r["model"], r["accuracy"], r["precision"], r["recall"], r["f1"], r["roc_auc"]))',
        'open(OUT+"/model_metrics.csv","w").write(chr(10).join(lines)+chr(10))',
        'lines=["rank,feature,logistic_abs_coef,rf_importance"]',
        'for r in top10: lines.append("%d,%s,%.4f,%.4f" % (r["rank"], r["feature"], r["logistic_abs_coef"], r["rf_importance"]))',
        'open(OUT+"/feature_top10.csv","w").write(chr(10).join(lines)+chr(10))',
        'json.dump(summary, open(OUT+"/ml_summary.json","w"), indent=2)',
    ]
    await session.write_file('/tmp/solve_ml.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_ml.py > /tmp/ml_solve.log 2>&1', check=False)
    metrics = [[r['model'], r['accuracy'], r['precision'], r['recall'], r['f1'], r['roc_auc']] for r in e['metrics']]
    top = [[r['rank'], r['feature'], r['logistic_abs_coef'], r['rf_importance']] for r in e['top10']]
    ods = build_ods({'Metrics': [['model', 'accuracy', 'precision', 'recall', 'f1', 'roc_auc']] + metrics, 'TopFeatures': [['rank', 'feature', 'logistic_abs_coef', 'rf_importance']] + top}, chart=True)
    await session.write_bytes(f'{OUT_DIR}/ml_dashboard.ods', ods)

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
    txt = await _read('model_metrics.csv')
    if txt:
        try:
            rows = parse_csv(txt); exp = e['metrics']
            if [r.get('model') for r in rows] == [r['model'] for r in exp]:
                score += 0.07
                ok = 0
                for g, r in zip(rows, exp):
                    try:
                        if all(abs(float(g[k]) - r[k]) <= 0.004 for k in ('accuracy', 'precision', 'recall', 'f1', 'roc_auc')):
                            ok += 1
                    except Exception:
                        pass
                score += 0.18 * ok / len(exp)
        except Exception:
            pass
    txt = await _read('feature_top10.csv')
    if txt:
        try:
            rows = parse_csv(txt); exp = e['top10']
            if len(rows) == len(exp) and all(str(g.get('feature')).strip() == r['feature'] and int(float(g.get('rank'))) == r['rank'] for g, r in zip(rows, exp)):
                score += 0.10
                ok = sum(1 for g, r in zip(rows, exp) if abs(float(g.get('logistic_abs_coef', -9)) - r['logistic_abs_coef']) <= 0.01 and abs(float(g.get('rf_importance', -9)) - r['rf_importance']) <= 0.005)
                score += 0.15 * ok / len(exp)
        except Exception:
            pass
    j = await _read('ml_summary.json')
    if j:
        try:
            g = json.loads(j); exp_s = e['summary']; passed = 0; total = 0
            for k, v in exp_s.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                try:
                    if isinstance(v, int) and not isinstance(v, bool): ok = (int(gv) == v)
                    elif isinstance(v, float): ok = (abs(float(gv) - v) <= max(0.01, 0.004))
                    else: ok = (str(gv).strip() == str(v))
                    if ok: passed += 1
                except Exception:
                    pass
            score += 0.25 * passed / total if total else 0.0
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/ml_dashboard.ods'):
            data = await session.read_bytes(f'{OUT_DIR}/ml_dashboard.ods')
            if ods_has_chart(data):
                score += 0.18
            body = zip_text(data) or ''
            if e['summary']['top_feature_logistic'] in body or 'logistic_regression' in body:
                score += 0.07
    except Exception:
        pass
    return [round(score, 3)]