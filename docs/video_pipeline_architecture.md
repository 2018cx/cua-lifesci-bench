# PALLA Pipeline 技术架构

**生命科学 / 医学视频 → CUA Benchmark 数据管线**

> 配套文档：`docs/video_pipeline_survey.md`（开源工具调研与 repo 清单）
> 图目录：`docs/architecture/`（5 张架构图，本文件相对路径引用）

---

## 1. 目标与范围

**目标**：把公开/授权/自录的生命科学、医学相关视频（优先**软件 GUI 教程/演示**），经过「搜索 → 排序 → 解析 → 结构化 → 任务化」，产出可编译为 `cua-bench` 原生任务的候选数据集。

| 项 | 内容 |
|---|---|
| 输入 | 软件/操作/语言组成的查询集 + 视频源（YouTube、Bilibili、GUI 数据集、已有视频库、自录屏） |
| 输出 | `manifests/segments.jsonl`、`task_candidates.jsonl`，以及可选的 `tasks/<slug>/`（cua-bench 任务目录） |
| 主线视频类型 | **A. 软件 GUI 教程视频**（ImageJ/Fiji、ChimeraX、PyMOL、Cytoscape、IGV、OpenEMR、OHIF、Zotero、LibreOffice、GIMP、QuPath 等）→ 可直接转为桌面 CUA 任务 |
| 旁支视频类型 | **B. 临床/实验操作视频**（手术、内镜、实验操作）→ 更适合医学视频 QA / 多模态理解基准，不是桌面 CUA；走同一套解析架构，但任务化层不同 |
| 非目标 | 视频生成模型训练数据、通用视频字幕工具、人工逐帧标注平台 |

**设计原则**

1. **Artifact-first / manifest-driven**：每个阶段都把产物落盘（JSONL / Parquet），字段带 provenance（source_url、时间戳、model_version、params_hash），可追溯、可增量重算。
2. **Composable & idempotent operators**：每个 stage 都是 `f(input_artifact, config) → output_artifact`；`cache_key = sha256(video_content_hash, stage, params, model_version)`，失败可断点续跑。
3. **Cheap-first funnel**：规则 → 轻量检测器 → 重型模型，成本与延迟逐级递增。
4. **CUA-specific**：GUI 相关性、步骤可切分、可任务化优先；**不复用生成式视频的“去文字/美学/运动量”过滤**。
5. **安全合规内建**：license/ToS、PHI 去标识、NSFW/敏感内容门控、人工抽检贯穿全流程。

**关键指标（每轮记录在 `stage_stats.json`）**

- `n_in / n_out / skip_reason`（每个 gate 的淘汰原因分布）
- 候选产出率、GUI 通过率、去重率、Top-K 人工抽检通过率（precision@K）
- 单任务成本（$/task）、单阶段延迟、最终可编译任务数 / 可解任务数

---

## 2. 总体架构

![图1 PALLA Pipeline 总体分层架构](architecture/fig1_overall_architecture.png)

| 层 | 职责 | 关键组件（开源工具） | 主要产物 |
|---|---|---|---|
| **L0 数据源层** | 视频来源 | YouTube / Bilibili / JoVE / MedTube / VuMedi；GUI-World、VideoGUI、GUI-Net-1M、Act2Cap；SurgPub-Video、MedVideoCap-55K、CMIVQA；自录屏/授权视频 | 候选 URL 与元数据 |
| **L1 搜索与采集层** | 发现候选、拉取元数据与视频 | `yt-dlp`（`ytsearch:` / `BiliBiliSearch`）、YouTube Data API v3、B 站 API、`WISE` / `SentrySearch` / `VIDXP` / `VideoRAG`（库内检索） | `queries.yaml` → `candidates.jsonl` |
| **L2 排序与筛选层** | 质量与相关性门控、去重 | 规则预筛；光标检测/GUI 判定（ScreenFilter 思路）；`blurdetect` / `DOVER` / `pyiqa`；`Qwen3-VL` judge；embedding / pHash 去重 | `shortlist.parquet` |
| **L3 解析与理解层** | 把视频转成时间对齐的多模态数据 | `PySceneDetect` / `TransNetV2`；`faster-whisper` / `FunASR` / `WhisperX`；`PaddleOCR` / VSE；`Qwen3-VL` / `InternVL` / `VideoCaptioner`；`GUI-Narrator` 模板；CLIP / VideoRAG embedding | `derived/{asr,ocr,captions,actions}.jsonl` |
| **L4 结构化与任务化层** | 合并为统一中间表示、生成任务候选、编译到 cua-bench | Segment Manifest schema v0；VideoGUI 三层标注结构；cua-bench 任务契约；负向探针与人工复核 | `segments.jsonl` → `task_candidates.jsonl` / `tasks/<slug>/` |
| **横切治理层** | 贯穿全链路 | license/ToS 字段、PHI 去标识、NSFW/敏感过滤、provenance、人工复核（HITL）、成本与产出观测 | 审计日志、复核记录 |
| **执行底座** | 编排、缓存、存储 | `Data-Juicer` YAML recipe（单机 → Ray 扩展）；content-hash 幂等缓存；`raw/ clips/ frames/ derived/ manifests/` 目录约定 | 可重跑 pipeline |

---

## 3. 端到端数据流（六阶段）

![图2 PALLA Pipeline 端到端数据流](architecture/fig2_e2e_dataflow.png)

### 3.1 阶段总表

| # | Stage | 输入 → 输出 | 核心工具 | 初始参数 / 阈值（建议，可调） |
|---|---|---|---|---|
| 1 | **查询构建** QUERY | 软件/操作清单 → `queries.yaml` | 模板 + LLM 扩展；中英双语；负向词 | 50–100 条种子查询；软件别名表（Fiji=ImageJ 等） |
| 2 | **检索与采集** DISCOVERY | queries → `candidates.jsonl` | `yt-dlp ytsearch:` / `BiliBiliSearch`、YouTube Data API、B 站 API；WISE/SentrySearch/VideoRAG（已有库） | 每查询 Top 20–50；频道 GUI 占比 ≥ 0.8 则整频道展开；元数据先採、视频按需下载 |
| 3 | **排序与门控** RANK | candidates → `shortlist.parquet` | 规则预筛 → GUI 屏幕门控 → 画质下限 + 去重 → Qwen3-VL rubric 打分 | 30s ≤ 时长 ≤ 20min；≥ 720p；光标可见率 ≥ 0.6–0.8、片段 ≥ 6s；去重 cosine ≥ 0.95 / pHash 汉明距 ≤ 6；Top-K ≤ 200 |
| 4 | **深度解析** PARSE | shortlist → `derived/*.jsonl` | PySceneDetect/TransNetV2 或动作事件切分；faster-whisper / FunASR / WhisperX；PaddleOCR / VSE；Qwen3-VL caption；GUI-Narrator 动作叙述 | 关键帧每段 6–10 帧（动作前/后）；OCR 1–2 fps + 文本 hash 去重；ASR 词级时间戳 |
| 5 | **结构化** STRUCTURE | derived → `segments.jsonl` | Manifest 合并；时间轴对齐；质量分与 provenance 回填 | segment 10–120s（动作/步骤边界优先）；schema v0 校验 |
| 6 | **任务化** TASKING | segments → `task_candidates.jsonl`、`tasks/<slug>/` | goal / subtasks / atomic actions（VideoGUI 三层）；cua-bench 编译；负向探针 + 人工复核 | 每候选 1 个 goal + 3–10 subtasks；至少 1 个可验证产物；复核通过才入册 |

### 3.2 各阶段要点

**Stage 1 · 查询构建**
- 构建三维查询矩阵：`软件 × 操作 × 语言`。种子软件：ImageJ/Fiji、ChimeraX、PyMOL、Cytoscape、IGV、OpenEMR、OHIF、Zotero、LibreOffice、GIMP、CellProfiler、QuPath、SnapGene、GraphPad Prism、FlowJo、RStudio、QIIME2、Galaxy 等。
- 查询模板示例：`"{software} tutorial"`、`"how to {action} in {software}"`、`"{software} {workflow} protocol"`、`"如何使用 {软件} {操作}"`、`"{software} analysis workflow"`。
- 负向关键词：`reaction`、`advertisement`、`promo`、`AI generated`、纯新闻播报等。
- 记录 `query → video` 映射，用于分析各查询的召回质量并迭代。

**Stage 2 · 检索与采集**
- `yt-dlp`：`ytsearch:` / `ytsearchdate:` / `BiliBiliSearch`，抓取标题、频道、时长、发布时间、字幕列表等元数据；遵守平台 ToS 与速率限制。
- 频道/关联扩充：抽样判定某频道是否以 GUI 教程为主（如占比 ≥ 80%），是则整频道拉取（借鉴 VideoAgentTrek 的 seed → channel expansion 思路）。
- 已有视频库：`WISE`（多模态检索）、`SentrySearch`（视频块 embedding + ChromaDB）、`VIDXP`、`VideoRAG`。
- 输出 `CandidateVideo`：`video_id, source_url, platform, title, channel, license, duration_s, resolution, fps, has_captions, language, content_hash, meta_json, status`。

**Stage 3 · 排序与门控**（详见 §4）
- **G1 硬门控**：license/ToS 可接受、NSFW/敏感 = 0、时长/分辨率/语言、光标可见率、非纯 PPT/人像讲解；失败写 `skip_reason`。
- **G2 软打分**：规则预筛 → GUI 屏幕门控 → 画质下限 + 去重 → VLM Judge（`Qwen3-VL`，rubric 见 §4）→ 加权分 + 阈值 θ / Top-K。
- 画质模型（`DOVER`、`pyiqa`）只作为**下限**使用（黑屏、花屏、过度压缩），不能拿来“去文字/去低美学”。

**Stage 4 · 深度解析**
- **切分**：普通教程可先用 `PySceneDetect` / `TransNetV2`；屏幕录制更推荐**动作事件切分**（光标移动/点击/键入/菜单变化），输出 `t_start / t_end`；每段抽 6–10 关键帧（动作前/后状态）。
- **ASR**：`faster-whisper` / `FunASR`（中文强）/ `WhisperX`（词级时间戳、说话人分离）；给医学/软件术语加 hotword prompt。
- **OCR**：`PaddleOCR` 对屏幕帧（菜单、对话框、数值、软件名）1–2 fps 识别并按文本 hash 去重；烧录字幕视频用 `VSE` 提硬字幕。
- **VLM Caption**：`Qwen3-VL`（或 `InternVL` / `VideoLLaMA3`）生成片段摘要与关键元素描述。
- **动作叙述**：对齐 `GUI-Narrator` 模板：`Action type · Element · Source · Destination · Purpose`，并附带证据帧与置信度；可参考 `GUI-Narrator`（Act2Cap）与 `VideoAgentTrek` 的 Video2Action 思路（事件定位 + 点击坐标/键入文本等参数抽取）。

**Stage 5 · 结构化**
- 把同一 segment 内的 ASR span、OCR block、keyframe、caption、action step 按时间戳对齐合并为 `SegmentRecord`。
- 补齐 `quality{}`、`provenance{}`、`embedding`。
- 写入 `segments.jsonl`（唯一事实来源，下游所有任务化都只读它）。

**Stage 6 · 任务化**
- 生成 `TaskCandidate`：`goal`（一句话目标）+ `subtasks[]`（VideoGUI middle-level）+ `atomic_actions[]`（atomic-level）+ `expected_state` + `checker_hint` + `evidence_ts[]`。
- 编译到 cua-bench：`main.py` 中 `@cb.tasks_config / @cb.setup_task / @cb.evaluate_task`；≥2 个初始状态变体；负向探针（无产物不能通过）；oracle / checker 设计。
- 人工复核：抽检、入册审批；失败样本回流为查询与 rubric 的负反馈。

---

## 4. 排序、门控与评分体系

![图3 PALLA Pipeline 排序门控与评分体系](architecture/fig3_ranking_funnel.png)

**两级门控 + 综合分**：

\[
S(v) = 0.30\,S_{rel} + 0.25\,S_{gui} + 0.15\,S_{legi} + 0.15\,S_{narr} + 0.15\,S_{task} - P_{risk}
\]

各维度取值 0–5；硬门控失败直接丢弃（不进入打分）；`P_risk` 为医学/隐私/合规风险惩罚。

| 维度 | 权重 | 主要信号 |
|---|---|---|
| 软件/主题相关性 `S_rel` | 0.30 | 标题/描述关键词、OCR 软件名、VLM 判定是否目标软件 |
| GUI 可操作性 `S_gui` | 0.25 | 屏幕共享占比、光标可见率、能否切出完整动作片段 |
| 可读性 `S_legi` | 0.15 | 分辨率、OCR 置信度、`blurdetect`、`DOVER` / `pyiqa` 下限分 |
| 旁白/字幕质量 `S_narr` | 0.15 | ASR 置信度、字幕可用性、是否步骤化讲解、音画同步 |
| 可任务化程度 `S_task` | 0.15 | 步骤可切分、起止状态清晰、结果可验证（checker 可写） |

**G1 硬门控（示例建议值）**：`license/ToS 可接受`、`NSFW/敏感 = 0`、`30s ≤ 时长 ≤ 20min`、`≥ 720p`、`光标可见率 ≥ 0.6`、`非纯 PPT/人像讲解`。

**反模式（与生成式视频管线不同）**：
- ✗ 用 `video_ocr_area_ratio_filter` 去“文字多”的视频——GUI 画面本来就文字密集；
- ✗ 用高美学阈值剔除“不好看”的屏幕录制；
- ✗ 把低运动量当低质；
- 上述过滤只用于质量**下限**（黑屏、花屏、过度压缩）。

**校准流程**：抽 6–10 帧关键帧 + ASR/OCR 摘要 → Qwen3-VL 输出各维度 0–5 分与依据 → 脚本按上式加权 → 人工 5% 抽检校准权重与阈值。**VLM 只负责给分，不直接决定入册。**

---

## 5. 数据模型与 Manifest 契约（Schema v0）

![图4 PALLA Pipeline 数据模型](architecture/fig4_data_model_manifest.png)

**实体关系**：`CandidateVideo (1) → (N) ScoreRecord`；`CandidateVideo (1) → (N) Segment`；`Segment (1) → (N) TranscriptSpan / OCRBlock / ActionStep`；`Segment (1) → (N) Embedding`；`Segment (N) → (1) TaskCandidate`。

| 实体 | 关键字段（schema v0） |
|---|---|
| **CandidateVideo** | `video_id (PK), platform, source_url, title, channel, license, fetched_at, duration_s, resolution, fps, has_captions, language, content_hash, meta_json, status` |
| **ScoreRecord** | `video_id (FK), stage, gate_results{rule, gui, quality}, s_rel, s_gui, s_legi, s_narr, s_task, p_risk, score, reasons[], model_versions, created_at` |
| **Embedding** | `video_id / segment_id (FK), model, dim, vector_ref, dedup_key (pHash / URL / sim)` |
| **Segment** | `segment_id (PK), video_id (FK), t_start, t_end, keyframes[], summary, quality{}, status, asr_span_ids[], ocr_ids[], action_step_ids[], caption, provenance{url, model_ver}` |
| **TranscriptSpan** | `span_id (PK), segment_id (FK), t_start, t_end, text, words[], confidence, engine` |
| **OCRBlock** | `ocr_id (PK), segment_id (FK), t, text, bbox[], confidence, engine, text_hash` |
| **ActionStep** | `step_id (PK), segment_id (FK), order, action_type (click/type/drag/scroll/menu), element, source, destination, purpose, params{click_xy, typed_text, hotkey}, evidence_frame, confidence` |
| **TaskCandidate** | `task_id (PK), segment_id (FK), goal, subtasks[], atomic_actions[], expected_state, checker_hint, evidence_ts[], review_status, cua_task_slug` |

**存储布局**

```
data/palla/
├── raw/{video_id}/video.mp4, info.json
├── clips/{video_id}/{segment_id}.mp4
├── frames/{video_id}/{segment_id}/kf_*.jpg
├── derived/{video_id}/asr.jsonl, ocr.jsonl, captions.jsonl, actions.jsonl, scores.json, embeddings.npy
├── manifests/
│   ├── candidates.jsonl          # 阶段 2 产物
│   ├── shortlist.parquet         # 阶段 3 产物
│   ├── segments.jsonl            # 阶段 5 产物（唯一事实来源）
│   └── task_candidates.jsonl     # 阶段 6 产物
└── report/
    ├── stage_stats.json          # n_in / n_out / skip_reason / 耗时 / 成本
    ├── review_log.jsonl
    └── cache_index.sqlite
```

**SegmentRecord 示例（JSON）**

```json
{
  "segment_id": "yt_AbC123__s0042",
  "video_id": "yt_AbC123",
  "t_start": 182.4,
  "t_end": 251.0,
  "keyframes": ["frames/yt_AbC123/yt_AbC123__s0042/kf_000.jpg", "frames/yt_AbC123/yt_AbC123__s0042/kf_001.jpg"],
  "summary": "在 ImageJ 中打开细胞克隆图像并执行 Gaussian Blur (sigma=1.5)",
  "quality": {"resolution": "1080p", "cursor_ratio": 0.86, "ocr_conf": 0.92, "dover": 3.1},
  "status": "accepted",
  "asr_span_ids": ["sp_001", "sp_002"],
  "ocr_ids": ["oc_011", "oc_012"],
  "action_step_ids": ["as_01", "as_02"],
  "caption": "ImageJ toolbar -> Process -> Filters -> Gaussian Blur dialog ...",
  "provenance": {"source_url": "https://www.youtube.com/watch?v=...", "model_ver": {"asr": "faster-whisper-large-v3", "vlm": "qwen3-vl-8b", "ocr": "paddleocr-2.9"}, "params_hash": "c0ffee..."}
}
```

---

## 6. 运行与部署架构

![图5 PALLA Pipeline 运行与部署架构](architecture/fig5_runtime_deployment.png)

| 维度 | v0 · 单机轻量（10²–10³ 视频） | v1 · 分布式扩展（10⁴+ 视频） |
|---|---|---|
| 编排 | Python CLI + pydantic schema；Data-Juicer YAML recipe（单进程/多进程） | Data-Juicer executor / Ray；job queue、重试与退避、配额调度 |
| 计算 | 本机 CPU/单 GPU；或调用 VLM API | CPU pool（ffmpeg/场景切分/光标检测）+ GPU pool（Qwen3-VL/ASR/OCR）+ API pool |
| 模型 | faster-whisper / FunASR、PaddleOCR、Qwen3-VL（8B/32B 本地或 API）、DOVER/pyiqa（可选） | 同上，多副本并发；vLLM 本地服务 |
| 存储 | `data/palla/` 本地目录 + JSONL/SQLite | 对象存储 S3/OSS/MinIO + Parquet manifests + 向量库 Chroma/Qdrant |
| 检索 | 文件级过滤 + grep/jsonl 查询 | WISE / SentrySearch / VideoRAG 服务化检索 |
| 治理 | 人工抽检、review_log | 复核 UI、dashboard、license/PHI/NSFW 门控与审计日志 |
| 升级触发 | — | 视频量 > 10³，或单轮处理需数小时/多模型并发 → 迁移 v1（**Stage 契约与 manifests schema 不变**） |

**Stage 契约与缓存**

```
Operator:   f(input_artifact, config) -> output_artifact     # 每阶段幂等、可单独重跑
Cache key:  sha256(video_content_hash, stage, params, model_version)   # 只补缺失，模型/参数变更自动失效
```

**Data-Juicer recipe 草图（YAML 形态）**

```yaml
project_name: palla-video-pipeline
dataset_path: ./data/palla/manifests/shortlist.parquet
export_path: ./data/palla/derived
process:
  - video_split_by_scene_mapper: {}            # 或自定义动作事件切分算子
  - video_duration_filter: {min_duration: 10, max_duration: 120}
  - video_captioning_from_vlm_mapper: {model: qwen3-vl}
  - video_deduplicator: {method: phash}
  # 自定义 GUI 算子：gui_cursor_filter / gui_action_narration_mapper
```

---

## 7. 技术选型总表（精简版；完整清单见 survey）

| 能力 | 首选 | 备选 / 备注 |
|---|---|---|
| 平台搜索与元数据 | `yt-dlp`（`ytsearch:`、`BiliBiliSearch`） | YouTube Data API v3、B 站 API（配额/ToS） |
| 库内语义检索 | `WISE`、`SentrySearch`、`VideoRAG` | `VIDXP`、`vitrivr`；向量库 Chroma/Qdrant |
| GUI 门控 / 光标检测 | 复现 ScreenFilter 思路（YOLO 光标检测） | `GUI-Narrator` 光标检测 + 关键帧选择 |
| 画质下限 | `ffmpeg blurdetect/freezedetect` | `DOVER`、`pyiqa`、`Q-Align`（仅下限/参考） |
| VLM Judge / Caption | `Qwen3-VL` | `InternVL`、`VideoLLaMA3` |
| 切分 / 抽帧 | `PySceneDetect`、`TransNetV2` | 动作事件切分（GUI-Narrator / Video2Action 思路） |
| ASR | `faster-whisper`、`FunASR`、`WhisperX` | `Whisper`；`VideoCaptioner`（一站式字幕） |
| 屏幕 OCR / 硬字幕 | `PaddleOCR` | VSE（硬字幕提取）、RapidOCR |
| GUI 动作结构化 | `GUI-Narrator`（Act2Cap） | `GUI-World`、`TongUI`、`Demo2Tutorial`、`VideoGUI`（任务格式） |
| 管线编排 | `Data-Juicer`（Apache-2.0） | `NeMo Curator` / `Cosmos Curator`（GPU 大规模）；`Open-Sora tools/data`（参考实现） |

> **待确认项**：VideoAgentTrek 论文宣称开源 ScreenFilter / Video2Action，但截至 2026-12-16 未检索到公开 repo，需按论文方法自行复现（YOLOv8x 光标检测、≥80% 帧含光标、≥6s 片段、2s 合并间隔）。

---

## 8. 安全、合规与数据治理

1. **许可与 ToS**：每条 CandidateVideo 必须带 `license` 字段；YouTube 下载受平台条款约束；JoVE、MedTube、VuMedi 多为付费/版权内容。不可再分发时，manifest 只存 `source_url + 时间戳 + 元数据`，不存原视频。
2. **隐私与医学安全**：临床/手术视频可能含 PHI（患者标识、病历号、人脸），需去标识或准入白名单；`video_nsfw_filter`/敏感内容分类器 + 人工复核；手术画面需伦理审查。
3. **溯源与审计**：所有记录带 `source_url、t_start/t_end、model_version、params_hash`；`review_log.jsonl` 记录抽检与审批结论。
4. **人工复核（HITL）**：抽样复核、rubric 校准、入册审批；VLM 只给分，不直接决定入册。
5. **数据保留**：可配置 raw 视频保留期限；仅保留 manifest + 派生文本/关键帧索引（节省存储并降低版权风险）。

---

## 9. 实施路线图（建议）

| 里程碑 | 周期 | 交付物 | 退出标准 |
|---|---|---|---|
| **M0 · 骨架** | 1 周 | `queries.yaml`、`candidates.jsonl`（yt-dlp 元数据搜索原型）、schema v0、manifest 存储 | 100 条候选入库；schema 校验通过；每查询召回可统计 |
| **M1 · 排序** | 2 周 | GUI 屏幕门控 + Qwen3-VL judge + 去重 + `shortlist.parquet` | 抽检 precision@20 ≥ 0.6；漏斗 `stage_stats.json` 产出 |
| **M2 · 解析** | 2 周 | ASR + OCR + VLM caption + 动作叙述 + `segments.jsonl` | 20 条视频完成解析；时间对齐抽检通过 |
| **M3 · 任务化** | 2 周 | `task_candidates.jsonl` + 5–10 个 cua-bench 任务目录 + 复核记录 | ≥ 5 个候选过审；≥ 2 个任务 oracle/checker 可跑 |

**下一步可立即做的三件事**

1. 确定首批种子软件清单与查询模板，生成 `queries.yaml`；
2. 把 §5 的 schema 写成 `pydantic` 模型 + JSON Schema 校验；
3. 跑通 `yt-dlp` 元数据检索 → `candidates.jsonl` 的最小脚本，统计各查询的候选数量。

---

## 10. 风险与开放问题

- **VideoAgentTrek 开源代码未找到**：ScreenFilter / Video2Action 需复现；可先用「VLM 抽帧 yes/no + 简单帧差」替代做 GUI 门控。
- **版权与 ToS**：大规模抓取/下载的合规边界；benchmark 发布时是否只发布 URL+元数据。
- **rubric 校准**：VLM judge 容易对“看起来像教程”的视频给高分；需要人工抽检闭环校准权重与阈值。
- **GUI 动作抽取误差**：点击坐标/键入文本抽取在低分辨率、缩放、非英文界面下误差大；需要 evidence frame 与人工抽检。
- **长视频成本**：VLM 抽帧 token 成本随视频时长增长；先用规则/GUI 门控把候选压到 Top-K 再投重模型。
- **中英文混合**：OCR/ASR 术语（软件名、菜单名、医学词汇）需定制词表与 hotword；中英字幕策略要统一。
- **两类别混用风险**：GUI 教程视频与临床操作视频不要混在同一个“CUA 任务”流里；后者应另设医学视频 QA/多模态理解管线。