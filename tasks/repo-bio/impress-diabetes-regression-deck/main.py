"""Repo-grounded task: diabetes regression study deck from scikit-learn dataset."""
from __future__ import annotations
import json, sys
from pathlib import Path
import cua_bench as cb

BENCH_ROOT = Path(__file__).resolve().parents[3]
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
from runners.bioinfo_lib import parse_csv  # noqa: E402
from runners.gui_viz_lib import png_info, build_odp, zip_names, zip_text, has_number_close  # noqa: E402

HERE = Path(__file__).resolve().parent
ASSETS, REF = HERE / 'assets', HERE / 'reference'
IN_DIR, OUT_DIR = '/home/cua/data', '/home/cua/out'
IMAGE = 'localhost:5000/lifesci-gui:1.3'

DESCRIPTION = (
    "你是一名临床医学机器学习研究员，使用镜像预装的 scikit-learn 1.6.1 分析其仓库自带糖尿病进展数据集（442 例患者、10 个基线特征），并用 **LibreOffice Impress 图形界面** 制作 4 页研究报告幻灯片。\n"
    "输入：/home/cua/data/diabetes_data_raw.csv.gz 与 diabetes_target.csv.gz（scikit-learn 仓库原始数据；也可用 sklearn.datasets.load_diabetes(as_frame=True) 读取等价数据）。\n\n"
    "请严格按以下固定流程建模（禁止调参）：\n"
    "1. train_test_split(test_size=0.2, random_state=42)。\n"
    "2. 模型 `linear_regression`：LinearRegression()；`ridge`：Ridge(alpha=1.0)；`random_forest`：RandomForestRegressor(n_estimators=200, random_state=42)。\n"
    "3. 在测试集计算 r2、mae、rmse（rmse=sqrt(MSE)），保留 4 位小数；best_model 取 r2 最大者；特征重要性取 linear_regression 系数绝对值最大的特征 top_feature 与其系数 top_feature_coef。\n\n"
    "交付物（写到 /home/cua/out/）：\n"
    "- regression_metrics.csv：列 model,r2,mae,rmse，三行依次 linear_regression、ridge、random_forest。\n"
    "- regression_summary.json：字段 n_samples, n_features, n_train, n_test, best_model, best_r2, best_mae, best_rmse, top_feature, top_feature_coef。\n"
    "- diabetes_plot.png：matplotlib 绘制 best_model 的 predicted vs actual 散点图（至少 1000x600）。\n"
    "- study_deck.odp：在 Impress 中制作至少 4 页报告：封面、数据与方法（含 n_samples/n_train/n_test）、结果页（嵌入 diabetes_plot.png 并写出 best_model 的 R2/MAE/RMSE、best_model 名称、top_feature 及其系数）、结论与下一步。\n"
    "数值保留至少 4 位小数。"
)

def _exp():
    return json.loads((REF / 'expected.json').read_text(encoding='utf-8'))

@cb.tasks_config
def load():
    return [cb.Task(task_id='impress-diabetes-regression-deck', description=DESCRIPTION,
                    metadata={'software': 'scikit-learn + LibreOffice Impress', 'workflow': 'T8,P11', 'domain': 'repo-bio', 'source_repo': 'scikit-learn/scikit-learn'},
                    computer={'provider': 'native', 'setup_config': {'os_type': 'linux', 'width': 1280, 'height': 900, 'image': IMAGE}})]

@cb.setup_task(split='train')
async def setup(task_cfg: cb.Task, session: cb.DesktopSession):
    await session.run_command(f'mkdir -p {IN_DIR} {OUT_DIR}', check=False)
    for n in ('diabetes_data_raw.csv.gz', 'diabetes_target.csv.gz'):
        await session.write_bytes(f'{IN_DIR}/{n}', (ASSETS / n).read_bytes())

@cb.solve_task(split='train')
async def solve(task_cfg: cb.Task, session: cb.DesktopSession):
    e = _exp()
    await session.run_command('mkdir -p ' + OUT_DIR, check=False)
    script = [
        'import json, numpy as np',
        'import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt',
        'from sklearn.datasets import load_diabetes',
        'from sklearn.model_selection import train_test_split',
        'from sklearn.linear_model import LinearRegression, Ridge',
        'from sklearn.ensemble import RandomForestRegressor',
        'from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error',
        f'OUT="{OUT_DIR}"',
        'd = load_diabetes(as_frame=True)',
        'X, y = d.data, d.target',
        'Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42)',
        'models = {"linear_regression": LinearRegression(), "ridge": Ridge(alpha=1.0), "random_forest": RandomForestRegressor(n_estimators=200, random_state=42)}',
        'metrics = []',
        'preds = {}',
        'for name in ("linear_regression", "ridge", "random_forest"):',
        '    m = models[name]; m.fit(Xtr, ytr); pr = m.predict(Xte); preds[name] = pr',
        '    metrics.append({"model": name, "r2": round(float(r2_score(yte, pr)),4), "mae": round(float(mean_absolute_error(yte, pr)),4), "rmse": round(float(np.sqrt(mean_squared_error(yte, pr))),4)})',
        'lin = models["linear_regression"]; coefs = lin.coef_; idx = int(np.argmax(np.abs(coefs)))',
        'best = max(metrics, key=lambda x: x["r2"])',
        'summary = {"n_samples": int(len(X)), "n_features": int(X.shape[1]), "n_train": int(len(Xtr)), "n_test": int(len(Xte)), "best_model": best["model"], "best_r2": best["r2"], "best_mae": best["mae"], "best_rmse": best["rmse"], "top_feature": str(X.columns[idx]), "top_feature_coef": round(float(coefs[idx]),4)}',
        'lines = ["model,r2,mae,rmse"]',
        'for r in metrics: lines.append("%s,%.4f,%.4f,%.4f" % (r["model"], r["r2"], r["mae"], r["rmse"]))',
        'open(OUT+"/regression_metrics.csv","w").write(chr(10).join(lines)+chr(10))',
        'json.dump(summary, open(OUT+"/regression_summary.json","w"), indent=2)',
        'pr = preds[summary["best_model"]]',
        'fig, ax = plt.subplots(figsize=(10,6), dpi=100)',
        'ax.scatter(yte, pr, alpha=0.7, color="#1f4e79")',
        'lims = [min(yte.min(), pr.min()), max(yte.max(), pr.max())]',
        'ax.plot(lims, lims, "r--", lw=1)',
        'ax.set_xlabel("Actual progression"); ax.set_ylabel("Predicted progression")',
        'ax.set_title("Diabetes progression: predicted vs actual (%s)" % summary["best_model"])',
        'fig.tight_layout(); fig.savefig(OUT+"/diabetes_plot.png", dpi=100); plt.close(fig)',
    ]
    await session.write_file('/tmp/solve_diabetes.py', '\n'.join(script) + '\n')
    await session.run_command('python3 /tmp/solve_diabetes.py > /tmp/diabetes_solve.log 2>&1', check=False)
    try:
        plot_bytes = await session.read_bytes(f'{OUT_DIR}/diabetes_plot.png')
    except Exception:
        plot_bytes = None
    s = e['summary']
    slides = [
        ['Diabetes Progression Regression Study', 'scikit-learn diabetes dataset - GUI + coding analysis'],
        ['Data and Methods', 'Samples: %d; features: %d; train/test split: %d/%d' % (s['n_samples'], s['n_features'], s['n_train'], s['n_test']), 'Models: linear_regression, ridge, random_forest (test_size=0.2, random_state=42)'],
        ['Results', 'Best model: %s; R2 = %.4f; MAE = %.4f; RMSE = %.4f' % (s['best_model'], s['best_r2'], s['best_mae'], s['best_rmse']), 'Top feature: %s (coef = %.4f); n_samples = %d; n_train = %d; n_test = %d' % (s['top_feature'], s['top_feature_coef'], s['n_samples'], s['n_train'], s['n_test'])],
        ['Conclusions and Next Steps', 'Linear regression gives the highest test R2 on the diabetes progression target', 'Next: external validation and nonlinear model comparison'],
    ]
    await session.write_bytes(f'{OUT_DIR}/study_deck.odp', build_odp(slides, image_png=plot_bytes))

@cb.evaluate_task(split='train')
async def evaluate(task_cfg: cb.Task, session: cb.DesktopSession) -> list[float]:
    e = _exp(); exp_rows = e['metrics']; exp_s = e['summary']; score = 0.0
    async def _read(n):
        try:
            if await session.file_exists(f'{OUT_DIR}/{n}'):
                return await session.read_file(f'{OUT_DIR}/{n}')
        except Exception:
            pass
        return None
    txt = await _read('regression_metrics.csv')
    if txt:
        try:
            rows = parse_csv(txt)
            if [r.get('model') for r in rows] == [r['model'] for r in exp_rows]:
                score += 0.07
                ok = sum(1 for g, r in zip(rows, exp_rows) if all(abs(float(g[k]) - r[k]) <= max(0.01 * abs(r[k]), 0.01) for k in ('r2', 'mae', 'rmse')))
                score += 0.18 * ok / len(exp_rows)
        except Exception:
            pass
    j = await _read('regression_summary.json')
    if j:
        try:
            g = json.loads(j); passed = 0; total = 0
            for k, v in exp_s.items():
                total += 1; gv = g.get(k)
                if gv is None: continue
                try:
                    if isinstance(v, int) and not isinstance(v, bool): ok = int(gv) == v
                    elif isinstance(v, float): ok = abs(float(gv) - v) <= max(0.01 * abs(v), 0.01)
                    else: ok = str(gv).strip() == str(v)
                    if ok: passed += 1
                except Exception:
                    pass
            score += 0.25 * passed / total if total else 0.0
        except Exception:
            pass
    try:
        if await session.file_exists(f'{OUT_DIR}/diabetes_plot.png'):
            b = await session.read_bytes(f'{OUT_DIR}/diabetes_plot.png')
            info = png_info(b)
            if info and info[0] >= 1000 and info[1] >= 600:
                score += 0.10
            if len(b) >= 10000:
                score += 0.05
    except Exception:
        pass
    try:
        if await session.file_exists(f'{OUT_DIR}/study_deck.odp'):
            data = await session.read_bytes(f'{OUT_DIR}/study_deck.odp')
            body = zip_text(data) or ''; names = zip_names(data)
            if body:
                pages = body.count('<draw:page ') + body.count('<draw:page>')
                s = e['summary']
                if pages >= 4:
                    score += 0.10
                elif pages >= 3:
                    score += 0.05
                checks = [(s['best_r2'], 0.002), (s['best_mae'], 0.05), (s['best_rmse'], 0.05), (s['n_samples'], 0.0), (s['n_train'], 0.0), (s['n_test'], 0.0), (s['top_feature_coef'], 1.0)]
                ok = 0
                for val, tol in checks:
                    if has_number_close(body, val, tol, pct=True): ok += 1
                score += 0.15 * ok / len(checks)
                if any(n.startswith('Pictures/') for n in names):
                    score += 0.05
                if s['best_model'] in body and s['top_feature'] in body:
                    score += 0.05
    except Exception:
        pass
    return [round(score, 3)]