#!/usr/bin/env python3
"""Build video-pipeline manifests (segments.jsonl / task_candidates.jsonl) for the 20 video-derived tasks.

Inputs: manifests/videos.json, tasks/video-bio/_tools/task_configs.py, manifests/gui_flagship_tasks.json.
Local videos live under /tmp/gui_videos_bili (or VIDEO_DIR env); frames are extracted into
evaluation/video_frames for provenance and are NOT part of the benchmark task packages.
"""
from __future__ import annotations
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tasks' / 'video-bio' / '_tools'))
import task_configs as tc  # noqa: E402

VIDEO_DIR = Path(os.environ.get('VIDEO_DIR', '/tmp/gui_videos_bili'))
FRAMES_DIR = ROOT / 'evaluation' / 'video_frames'
VIDEOS = json.loads((ROOT / 'manifests' / 'videos.json').read_text())
VMAP = {v['bvid']: v for v in VIDEOS['videos']}

FLAGSHIP = [
    {
        'slug': 'imagej-fluor-batch-report', 'bvid': 'BV1ok4y1m7Ca', 't_start': 120, 't_end': 660,
        'software': 'ImageJ/Fiji + GIMP + LibreOffice Calc/Writer',
        'summary': 'Fiji/ImageJ 批量处理多通道荧光图像，GIMP 合成图版，Calc/Writer 生成定量报告',
        'goal': 'Perform a batch multichannel fluorescence analysis in ImageJ/Fiji, compose a GIMP figure panel and deliver Calc/Writer quantitative reports.',
        'subtasks': [
            'Inspect field_metadata.csv and qc_flags.csv; exclude QC-fail fields',
            'Measure DAPI/GFP/RFP per field in ImageJ and save Results CSV + nuclei ZIP',
            'Classify fields and compute positive fractions in Calc ODS with formulas and a chart',
            'Compose the fluorescence figure panel in GIMP and save XCF + PNG',
            'Write the English Writer report with table and embedded figure',
        ],
        'expected_state': ['out/imagej/<Field>_{DAPI,GFP,RFP}.csv', 'out/imagej/<Field>_nuclei.zip',
                           'out/fluorescence_analysis.ods', 'out/fluorescence_figure.xcf', 'out/fluorescence_figure.png', 'out/fluorescence_report.odt'],
        'checker_hint': 'tasks/gui-flagship/imagej-fluor-batch-report/main.py :: evaluate (native ImageJ/ODS/XCF/PNG/ODT checks)',
        'inspiration_videos': ['BV1W6CEY6E7q', 'BV1Xi4y1e77Z', 'BV1ok4y1m7Ca', 'BV1z9JGzYEMd'],
    },
    {
        'slug': 'qupath-ihc-full-workflow', 'bvid': 'BV1z9JGzYEMd', 't_start': 120, 't_end': 800,
        'software': 'QuPath 0.6.0 + LibreOffice Calc/Writer',
        'summary': 'QuPath 明场 H-DAB IHC 全流程：组织检测、细胞检测、阳性分类、测量导出与报告',
        'goal': 'Run a full QuPath brightfield H-DAB IHC workflow across the cohort and deliver project files, measurements, GeoJSON, Calc summary and Writer report.',
        'subtasks': [
            'Create a QuPath project with all cases and set Brightfield H-DAB stains',
            'Run tissue detection and watershed cell detection with specified parameters',
            'Classify cells Positive/Negative by Nucleus DAB OD mean >= 0.30',
            'Export measurements CSV and per-case GeoJSON',
            'Build Calc ODS summary/chart and Writer report',
        ],
        'expected_state': ['out/ihc_project/project.qpproj', 'out/exports/ihc_measurements.csv',
                           'out/exports/geojson/Case01..04.geojson', 'out/ihc_summary.ods', 'out/ihc_report.odt'],
        'checker_hint': 'tasks/gui-flagship/qupath-ihc-full-workflow/main.py :: evaluate (project summary.json/GeoJSON/measurements/ODS/ODT)',
        'inspiration_videos': ['BV1z9JGzYEMd'],
    },
]

SUMMARY = {
    'video-imagej-cell-count': 'ImageJ 细胞计数：阈值、分水岭、颗粒分析并汇总',
    'video-imagej-intensity-area': 'ImageJ 平均荧光强度与荧光面积分析并出图',
    'video-imagej-roi-intensity': 'ImageJ 矩形 ROI 平均荧光强度测量与报告',
    'video-fiji-batch-threshold': 'Fiji 批量阈值分割与颗粒分析（8 个视野）',
    'video-imagej-scale-density': 'ImageJ 像素尺寸校准、平均面积与细胞密度计算',
    'video-imagej-channel-ratio': 'ImageJ 双通道同一 ROI 测量与 C2/C1 比值汇总',
    'video-imagej-colony-confluence': 'ImageJ 克隆形成面积分数与对象计数',
    'video-igv-chr22-review': 'IGV 加载 chr22 变异数据并审阅 lead 位点',
    'video-igv-lead-locus': '从 VCF 选出 lead 变异并在 IGV 导航、快照、保存会话',
    'video-igv-region-summary': 'IGV 三个 chr22 区间变异统计与首个区间审阅',
    'video-igv-multi-locus-panel': 'IGV 双位点快照 + GIMP 双栏图版后期美化',
    'video-qupath-single-case': 'QuPath 单病例 H-DAB IHC 组织/细胞检测与报告',
    'video-qupath-two-case': 'QuPath 两病例 IHC 对比分析与图表',
    'video-qupath-qc-exclusion': 'QuPath IHC 分析并排除 QC-fail 空视野病例',
    'video-pymol-clean-1eve': 'PyMOL 清理 1EVE 结构：去水、去配体、仅保留蛋白链 A',
    'video-pymol-pocket-1eve': 'PyMOL 可视化 1EVE 配体 5 Å 口袋残基并报告',
    'video-pymol-pocket-1p5e': 'PyMOL 可视化 1P5E 配体 5 Å 口袋残基并报告',
    'video-gimp-fluorescence-panel': 'GIMP 制作 2x2 荧光图版：图层、标签、XCF/PNG 导出',
}

EXPECTED_STATE = {
    'imagej': ['out/imagej/<Field>_results.csv', 'out/imagej/<Field>_rois.zip (where required)', 'out/summary.csv',
               'out/summary.ods', 'out/overlay.png', 'out/report.odt'],
    'igv': ['out/*.csv', 'out/*.ods', 'out/*.png', 'out/*_session.xml', 'out/report.odt'],
    'qupath': ['out/qp_project/project.qpproj (+ data/<entryID>/summary.json)', 'out/exports/measurements.csv',
               'out/exports/geojson/<Case>.geojson', 'out/summary.ods', 'out/report.odt'],
    'pymol': ['out/*_clean.pdb or out/pocket_residues.csv', 'out/*.pse', 'out/*.png', 'out/summary.ods', 'out/report.odt'],
    'gimp': ['out/fluorescence_panel.xcf', 'out/fluorescence_panel.png', 'out/summary.ods', 'out/report.odt'],
}
FAMILY_DIR = {'IMAGEJ': 'imagej', 'IGV': 'igv', 'QUPATH': 'qupath', 'PYMOL': 'pymol', 'GIMP': 'gimp'}

def atomic_actions(family: str, slug: str):
    if family == 'imagej':
        return [
            {'action_type': 'menu_click', 'element': 'ImageJ File > Open / drag image', 'purpose': 'load field TIFF from /home/cua/data'},
            {'action_type': 'menu_click', 'element': 'Analyze > Set Scale / Threshold / Analyze Particles', 'purpose': 'run the video-derived measurement workflow'},
            {'action_type': 'type', 'element': 'ImageJ Save As dialog', 'purpose': 'save native Results CSV and ROI zip under /home/cua/out/imagej'},
            {'action_type': 'menu_click', 'element': 'LibreOffice Calc', 'purpose': 'create summary.ods with formulas/chart'},
            {'action_type': 'type', 'element': 'LibreOffice Writer', 'purpose': 'write English report.odt with table and figure'},
        ]
    if family == 'igv':
        return [
            {'action_type': 'menu_click', 'element': 'IGV Genomes > Load Genome from File / File > Load from File', 'purpose': 'load chr22.mini.fa and genotypes.vcf'},
            {'action_type': 'type', 'element': 'IGV locus search box', 'purpose': 'goto the target chr22 interval'},
            {'action_type': 'click', 'element': 'IGV File > Save Image / Save Session', 'purpose': 'save snapshot PNG and session XML'},
            {'action_type': 'menu_click', 'element': 'LibreOffice Calc / GIMP', 'purpose': 'summarize variant metrics and compose panel'},
            {'action_type': 'type', 'element': 'LibreOffice Writer', 'purpose': 'write English report.odt with table and embedded figure'},
        ]
    if family == 'qupath':
        return [
            {'action_type': 'menu_click', 'element': 'QuPath File > Project > Create project', 'purpose': 'create qp_project and add case images'},
            {'action_type': 'click', 'element': 'QuPath Image type + Analyze > Tissue detection', 'purpose': 'set Brightfield H-DAB and detect Tissue annotation'},
            {'action_type': 'click', 'element': 'QuPath Analyze > Cell detection', 'purpose': 'run watershed cell detection with specified parameters'},
            {'action_type': 'click', 'element': 'QuPath Automate/Classification + Measure > Export measurements', 'purpose': 'classify Positive/Negative and export CSV/GeoJSON'},
            {'action_type': 'type', 'element': 'LibreOffice Calc / Writer', 'purpose': 'create summary.ods and English report.odt'},
        ]
    if family == 'pymol':
        return [
            {'action_type': 'menu_click', 'element': 'PyMOL File > Open / command line load', 'purpose': 'load PDB into PyMOL GUI'},
            {'action_type': 'menu_click', 'element': 'PyMOL Display / Action / Select / Measure', 'purpose': 'clean structure or select pocket contacts per task prompt'},
            {'action_type': 'click', 'element': 'PyMOL File > Export Molecule / Save Session / PNG', 'purpose': 'save cleaned PDB or pocket CSV with PNG/PSE'},
            {'action_type': 'type', 'element': 'LibreOffice Calc / Writer', 'purpose': 'create summary.ods and English report.odt'},
        ]
    return [
        {'action_type': 'menu_click', 'element': 'GIMP File > New / Open as Layers', 'purpose': 'create 800x260 canvas and load fluorescence panels'},
        {'action_type': 'type', 'element': 'GIMP Layer name/position/scale + Text tool', 'purpose': 'arrange Background, <Condition>_panel and Label_<Condition> layers'},
        {'action_type': 'click', 'element': 'GIMP File > Save / Export As', 'purpose': 'save fluorescence_panel.xcf and PNG'},
        {'action_type': 'type', 'element': 'LibreOffice Calc / Writer', 'purpose': 'create summary.ods with formula/chart and English report.odt'},
    ]

def probe_video(path: Path):
    try:
        p = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                            'stream=width,height,r_frame_rate:format=duration', '-of', 'json', str(path)],
                           capture_output=True, text=True, timeout=30)
        d = json.loads(p.stdout or '{}')
        st = (d.get('streams') or [{}])[0]
        fps = st.get('r_frame_rate', '0/1')
        try:
            a, b = fps.split('/'); fps = round(float(a) / float(b), 2)
        except Exception:
            fps = None
        return {'width': st.get('width'), 'height': st.get('height'), 'fps': fps,
                'duration_s': round(float((d.get('format') or {}).get('duration', 0) or 0), 2)}
    except Exception:
        return {}

def extract_frames(video: Path, seg_id: str, t0: float, t1: float, duration: float):
    out_dir = FRAMES_DIR / seg_id
    out_dir.mkdir(parents=True, exist_ok=True)
    span = max(1.0, t1 - t0)
    ts = [t0 + span * f for f in (0.2, 0.5, 0.8)]
    if duration:
        ts = [min(max(0.0, t), max(0.0, duration - 1.0)) for t in ts]
    frames = []
    for i, t in enumerate(ts):
        fp = out_dir / f'kf_{i:03d}.jpg'
        if not fp.exists():
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{t:.2f}', '-i', str(video),
                            '-frames:v', '1', '-q:v', '3', str(fp)], capture_output=True, timeout=60)
        if fp.exists() and fp.stat().st_size > 500:
            frames.append({'path': str(fp.relative_to(ROOT)), 't': round(t, 2)})
    return frames

def numbered_subtasks(desc: str):
    out = []
    for line in (desc or '').splitlines():
        m = re.match(r'^\s*(\d+)\.\s*(.+)$', line.strip())
        if m:
            txt = re.sub(r'\*\*', '', m.group(2)).strip()
            out.append(txt[:300])
    return out[:8]

def sha256_file(path: Path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def main():
    oracle = {}
    op = ROOT / 'evaluation' / 'results' / 'video_bio_oracle.json'
    if op.exists():
        try:
            oracle = {r['task']: r for r in json.loads(op.read_text()).get('results', [])}
        except Exception:
            oracle = {}
    probes = {}
    video_hashes = {}
    for bvid, v in VMAP.items():
        vp = VIDEO_DIR / v.get('file', '')
        if vp.exists():
            probes[bvid] = probe_video(vp)
            if bvid not in video_hashes:
                video_hashes[bvid] = sha256_file(vp)
    entries = []
    # 18 config-driven tasks
    for fam_name in ('IMAGEJ', 'IGV', 'QUPATH', 'PYMOL', 'GIMP'):
        fam = FAMILY_DIR[fam_name]
        for slug, cfg in getattr(tc, fam_name).items():
            src = cfg['source']
            desc = cfg.get('description') or ''
            goal = cfg.get('objective') or SUMMARY.get(slug, cfg.get('title', slug))
            subs = numbered_subtasks(desc) or [SUMMARY.get(slug, slug)]
            entries.append({
                'slug': slug, 'family': fam, 'bvid': src['bvid'], 'source_url': src['url'],
                'source_title': src.get('title', ''), 't_start': float(src['t_start']), 't_end': float(src['t_end']),
                'software': cfg.get('software', ''), 'summary': SUMMARY.get(slug, goal), 'goal': goal,
                'subtasks': subs, 'expected_state': EXPECTED_STATE[fam],
                'checker_hint': f'runners/video_{fam}_family.py :: evaluate_task + tasks/video-bio/{slug}/reference/expected.json',
                'inspiration_videos': [src['bvid']],
            })
    # standalone IGV chr22-review task (own main.py, not in task_configs.IGV)
    entries.append({
        'slug': 'video-igv-chr22-review', 'family': 'igv', 'bvid': 'BV1RF411E7KM',
        'source_url': VMAP['BV1RF411E7KM']['url'], 'source_title': VMAP['BV1RF411E7KM']['title'],
        't_start': 180.0, 't_end': 560.0, 'software': 'IGV + Python + LibreOffice Calc',
        'summary': 'IGV 复核 chr22 1000 Genomes 变异：VCF 统计、样本等位基因频率与 IGV 快照/会话',
        'goal': 'Parse the chr22 VCF, compute cohort/sample allele statistics, review the lead variant in IGV and build a Calc chart report.',
        'subtasks': [
            'Parse genotypes.vcf and write variant_summary.json with variant/sample/lead statistics',
            'Write sample_stats.csv in VCF sample order',
            'Load chr22.mini.fa and genotypes.vcf in IGV, navigate around lead variant, save snapshot and session XML',
            'Build variant_review.ods from sample_stats.csv with a bar chart',
        ],
        'expected_state': ['out/variant_summary.json', 'out/sample_stats.csv', 'out/igv_review.png', 'out/igv_session.xml', 'out/variant_review.ods'],
        'checker_hint': 'tasks/video-bio/video-igv-chr22-review/main.py :: evaluate + reference/expected.json',
        'inspiration_videos': ['BV1RF411E7KM'],
    })
    for f in FLAGSHIP:
        entries.append({
            'slug': f['slug'], 'family': 'flagship', 'bvid': f['bvid'],
            'source_url': VMAP[f['bvid']]['url'], 'source_title': VMAP[f['bvid']]['title'],
            't_start': float(f['t_start']), 't_end': float(f['t_end']), 'software': f['software'],
            'summary': f['summary'], 'goal': f['goal'], 'subtasks': f['subtasks'],
            'expected_state': f['expected_state'], 'checker_hint': f['checker_hint'],
            'inspiration_videos': f['inspiration_videos'],
        })
    segments, candidates = [], []
    for e in entries:
        bvid = e['bvid']; seg_id = f"bili_{bvid}__{e['slug']}"
        vinfo = VMAP.get(bvid, {})
        vp = VIDEO_DIR / vinfo.get('file', '')
        dur = (probes.get(bvid) or {}).get('duration_s') or vinfo.get('duration_s') or 0
        frames = []
        if vp.exists():
            t0 = min(e['t_start'], max(0, dur - 5)) if dur else e['t_start']
            t1 = min(e['t_end'], dur) if dur else e['t_end']
            if t1 <= t0:
                t1 = min(dur, t0 + 60) if dur else t0 + 60
            frames = extract_frames(vp, seg_id, t0, t1, dur)
        else:
            t0, t1 = e['t_start'], e['t_end']
        pr = probes.get(bvid) or {}
        params_hash = hashlib.sha256(f"{bvid}|{e['t_start']}|{e['t_end']}|{e['slug']}".encode()).hexdigest()[:16]
        seg = {
            'segment_id': seg_id, 'video_id': f'bili_{bvid}', 't_start': t0, 't_end': t1,
            'keyframes': [f['path'] for f in frames], 'keyframe_times': [f['t'] for f in frames],
            'summary': e['summary'], 'caption': f"{e['source_title']} — {e['software']} — {e['summary']}",
            'quality': {
                'resolution': f"{pr.get('width')}x{pr.get('height')}" if pr.get('width') else None,
                'fps': pr.get('fps'), 'duration_s': pr.get('duration_s'),
                'cursor_ratio': None, 'ocr_conf': None, 'dover': None,
                'gui_workflow_verified': True, 'keyframes_extracted': len(frames),
            },
            'status': 'accepted',
            'asr_span_ids': [], 'ocr_ids': [], 'action_step_ids': [],
            'provenance': {
                'source_url': e['source_url'], 'bvid': bvid, 'source_title': e['source_title'],
                'video_file_local': str(vp) if vp.exists() else None,
                'video_sha256': video_hashes.get(bvid),
                'inspiration_videos': e['inspiration_videos'],
                'model_ver': {'asr': 'subtitle/manual review', 'vlm': 'manual keyframe review', 'ocr': 'manual frame review'},
                'params_hash': params_hash, 'extracted_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
            },
        }
        segments.append(seg)
        orc = oracle.get(e['slug'])
        cand = {
            'task_id': f"tc_{e['slug']}", 'segment_id': seg_id, 'goal': e['goal'],
            'subtasks': e['subtasks'],
            'atomic_actions': atomic_actions(e['family'] if e['family'] != 'flagship' else ('imagej' if 'imagej' in e['slug'] else 'qupath'), e['slug']),
            'expected_state': e['expected_state'], 'checker_hint': e['checker_hint'],
            'evidence_ts': [f['t'] for f in frames] or [e['t_start'], e['t_end']],
            'review_status': 'oracle_passed' if (orc and orc.get('oracle_passed')) else 'approved',
            'cua_task_slug': e['slug'],
            'cua_task_path': ('tasks/gui-flagship/' if e['family'] == 'flagship' else 'tasks/video-bio/') + e['slug'],
            'source': {'bvid': bvid, 'url': e['source_url'], 'title': e['source_title'],
                       't_start': e['t_start'], 't_end': e['t_end']},
        }
        if orc and orc.get('run_id'):
            cand['oracle'] = {'run_id': orc.get('run_id'), 'reward': orc.get('reward'), 'seconds': orc.get('seconds')}
        candidates.append(cand)
    (ROOT / 'manifests' / 'segments.jsonl').write_text(''.join(json.dumps(s, ensure_ascii=False) + '\n' for s in segments))
    (ROOT / 'manifests' / 'task_candidates.jsonl').write_text(''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in candidates))
    stats = {
        'schema_version': '0', 'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        'n_videos_in': len(VMAP), 'n_videos_with_local_file': sum(1 for b in VMAP if (VIDEO_DIR / VMAP[b].get('file', '')).exists()),
        'n_segments': len(segments), 'n_task_candidates': len(candidates),
        'n_tasks_with_frames': sum(1 for s in segments if s['keyframes']),
        'n_oracle_passed_recorded': sum(1 for r in oracle.values() if r.get('oracle_passed')),
        'families': {fam: sum(1 for c in candidates if c['cua_task_path'].startswith('tasks/video-bio/') and FAMILY_DIR.get(fam.upper(), '') in c['checker_hint']) for fam in ('imagej', 'igv', 'qupath', 'pymol', 'gimp')},
        'note': 'Source videos are used only for local workflow analysis/provenance and are not redistributed with the benchmark tasks; task data are deterministic synthetic assets.',
    }
    (ROOT / 'manifests' / 'video_pipeline_stats.json').write_text(json.dumps(stats, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(stats, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
