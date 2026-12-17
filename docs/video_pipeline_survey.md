# 视频数据 Pipeline 开源工具调研（面向 LifeSci-CUA-Bench）

> 技术架构总结见 `docs/video_pipeline_architecture.md`（含 5 张架构图，位于 `docs/architecture/`）。

调研日期：2026-12-16。目标：为「基于生命科学/医学视频构建 CUA benchmark」梳理开源可用的
**搜索视频 → 排序/筛选视频 → 处理成模型可理解的形式** 整条前处理 pipeline，以及可直接借鉴的
GUI-video 数据挖掘工作。

> 说明：GitHub star 数为 2026-12-16 通过 GitHub API / 页面查询所得，仅供体量参考；
> 许可证以仓库当前声明为准，引入前请再核对。

---

## 0. 结论先行

1. **没有单一 repo 能覆盖「生命科学视频搜索 → CUA 专用排序 → 任务化解析」全流程**，需要组合：
   - 通用视频清洗/加工：`Data-Juicer`（最贴合"可组合算子 + YAML recipe"）、`NeMo Curator` / `Cosmos Curator`（GPU 大规模）、`Open-Sora` 的 `tools/data`（轻量参考实现）。
   - GUI/屏幕录制视频专用：`GUI-Narrator`、`GUI-World`、`VideoGUI`、`TongUI`、`Demo2Tutorial`、`VideoAgentTrek`（方法论文，宣称开源 ScreenFilter/Video2Action，但暂未检索到公开 repo）。
   - 本地视频语义检索/索引：`WISE`、`SentrySearch`、`VidXP`、`VideoRAG`、`vitrivr`。
   - 搜索抓取：`yt-dlp`（`ytsearch:` / `BiliBiliSearch` + 元数据）、YouTube Data API v3、B 站 API。
2. **重要提醒（领域差异）**：生成式视频数据管线里的常见过滤（去文字密集、低美学分、低运动量）
   对 GUI 教程视频恰恰是**反向的**——GUI 画面文字多、美学分低、运动少。CUA 排序 rubric 必须重写：
   屏幕共享/光标可见、目标软件匹配、步骤可切分、旁白/字幕质量、文字清晰度、可任务化、合规。
3. 对 `LifeScience-Med CUABench`，建议先做 v0 轻量脚本链（yt-dlp 元数据搜索 → 光标/GUI 筛选 →
   Qwen3-VL 打分 → 场景/动作切分 + ASR + OCR + 关键帧/动作叙述 → 落 JSON manifest），
   用 `Data-Juicer` 的 YAML 形态固化算子；等量级上来再考虑 NeMo/Cosmos Curator。

---

## 1. 总览：Pipeline 各阶段与候选 Repo

| 阶段 | 需求 | 首选候选 | 备选/补充 |
|---|---|---|---|
| 搜索/发现 | 按主题找候选视频、拿元数据/字幕 | `yt-dlp`、YouTube Data API v3、B 站 API | 平台内检索：JoVE / MedTube / VuMedi / iBiology；HF 数据集（GUI-World、VideoGUI、GUI-Net-1M） |
| 检索/索引 | 已有视频库内自然语言找片段 | `WISE`、`SentrySearch`、`VidXP` | `VideoRAG`、`vitrivr`、`diveXplore` |
| 排序/筛选 | 画质、相关性、GUI 相关性、去重 | `DOVER`、`Q-Align/OneAlign`、`pyiqa`、自定义 VLM judge | `Data-Juicer` video filters、`NeMo Curator` filters、`ScreenFilter` 思路（光标检测） |
| 切分/抽帧 | 镜头切分、关键帧 | `PySceneDetect`、`TransNetV2` | FFmpeg / PyAV / Decord；`video_split_by_scene_mapper` |
| 语音/字幕 | ASR + 时间戳 | `Whisper`、`faster-whisper`、`WhisperX` | `FunASR`（中文强）、`VideoCaptioner`（一站式字幕） |
| 屏幕文字 | OCR / 硬字幕提取 | `PaddleOCR`（或 RapidOCR） | `Video-Subtitle-Extractor`（硬字幕）、`video_ocr_area_ratio_filter` |
| 视频理解 | 字幕生成、VLM 描述 | `Qwen3-VL`、`InternVL`、`VideoLLaMA3` | Data-Juicer captioning mappers、`VideoRAG` |
| GUI 动作结构化 | 屏幕操作 → 步骤/动作 JSON | `GUI-Narrator`（Act2Cap） | `GUI-World`、`TongUI`、`Demo2Tutorial`、`VideoGUI`、`VideoAgentTrek/Video2Action`（方法） |
| 编排/管线 | 可复现、可扩展 | `Data-Juicer`（Apache-2.0，7.3k★） | `NeMo Curator`（Apache-2.0，1.9k★）、`Cosmos Curator`、`Open-Sora tools/data` |

---

## 2. 阶段一：搜索视频（发现候选）

### 2.1 平台搜索 + 抓取（获取候选与元数据）

| Repo/工具 | 体量/许可 | 能力 | 备注 |
|---|---|---|---|
| [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp) | 216k★ / Unlicense | `ytsearch:`/`ytsearchdate:`、`BiliBiliSearch`、频道搜索、元数据、字幕、下载 | 事实标准；用于搜索元数据 + 后续下载。注意平台 ToS |
| YouTube Data API v3 | 官方 API（配额） | 官方搜索、视频/频道元数据、字幕列表 | TongUI 论文用 Google API + YouTube 官方 API 搜索 |
| B 站搜索 API / `bilibili-api-python` | 社区维护 | 中文教程视频搜索、分段/字幕 | TongUI 用非官方 API 检索 B 站/TikTok |
| Pexels / Pixabay / Internet Archive API | 官方 API | CC0/公共领域素材或档案视频 | 适合无版权风险素材，但专业软件教程少 |

**参考的搜索策略（来自 GUI 视频挖掘论文）：**

- **VideoAgentTrek**：用种子关键词（如 "Excel tutorial"）搜索 → 识别 GUI 视频占比 ≥80% 的"高质量频道" →
  整频道扩充（55k 候选 / ~10k 小时）→ ScreenFilter 过滤。可迁移为：按生命科学软件名（ImageJ/Fiji、
  ChimeraX、PyMOL、Cytoscape、IGV、OpenEMR、OHIF、Zotero、LibreOffice、GIMP、CellProfiler、QuPath、
  SnapGene、GraphPad Prism、FlowJo、RStudio 等）建种子查询 + 频道扩充。
- **TongUI**：LLM 扩展 task seeds → 作为关键词去 YouTube/Bilibili/TikTok 检索 → 教程处理。
- 查询词建议中英双语（YouTube 英文教程为主，B 站中文教程补充），并保留 `source_url, title,
  channel, license, duration, publish_date, captions_available, language` 等元数据做 manifest。

### 2.2 生命周期内/本地视频库的语义检索（搜索已下载的视频集）

| Repo | 体量/许可 | 能力 | 备注 |
|---|---|---|---|
| [WISE (VGG Oxford)](https://gitlab.com/vgg/wise/wise) | Apache-2.0 / GitLab | 自然语言 + 反图查询，场景/物体/人脸/音频/语音逐项检索，元数据过滤；支持百万图/千小时视频 | 可本地部署；学术/媒体档案场景成熟（SIGIR 2026） |
| [ssrajadh/sentrysearch](https://github.com/ssrajadh/sentrysearch) | 4.6k★ / Apache-2.0 | 视频切块 → 原生视频 embedding（Gemini Embedding 2 或本地 Qwen3-VL）→ ChromaDB；返回并裁剪片段 | 最接近"开箱即用本地语义搜视频"；Qwen3-VL 本地免费 |
| [grayhatdevelopers/vidxp](https://github.com/grayhatdevelopers/vidxp) | 75★ / MIT | 字幕 + 场景 + embedding 索引，自然语言搜索 | 新项目（2026），成熟度低但可读 |
| [HKUDS/VideoRAG](https://github.com/HKUDS/VideoRAG) | 3.6k★ | 长视频语料的双通道索引（文本知识图谱 + 多模态 embedding），跨视频检索/问答 | KDD 2026；适合把数百小时视频做成可检索知识库 |
| [vitrivr](https://vitrivr.org/) / diveXplore | 开源研究栈 | 多媒体检索（VBS 比赛栈），CLIP/co-embedding、时序查询 | 偏传统多媒体检索，工程重 |

> 注：`VideoDB`、`Twelve Labs` 是闭源 SaaS（有 SDK），不算开源 repo，不计入首选。

### 2.3 现成的生命科学/医学视频数据源（可跳过冷启动搜索）

- **GUI 类（更贴近 CUA）**：
  - [showlab/VideoGUI](https://github.com/showlab/VideoGUI)：178 tasks / 463 subtasks，11 个视觉密集软件（Photoshop、Premiere、Stable Diffusion WebUI 等），NeurIPS 2024 D&B；分层标注（high/middle/atomic）。
  - [GUI-World](https://gui-world.github.io/)（HF: `ONE-Lab/GUI-World`）：6 类 GUI 场景、>12k 视频、100k queries。
  - [TongUI](https://github.com/TongUI-agent/TongUI-agent)（AAAI 2026）：GUI-Net-1M / GUI-Net-1M 数据集（HF: `Bofeee5675/GUI-Net-1M`），教程视频→轨迹。
- **医学/手术类（偏视频 QA，不是桌面 CUA）**：
  - [SurgPub-Video](https://github.com/Yaoqian-Li/SurgPub-Video)：3,000+ 手术视频、25M 标注帧、11 专科；AAAI 2026。
  - MedGen / MedVideoCap-55K（arXiv:2507.05675）：55k 医学视频片段 + 文本 caption（生成式用途）。
  - CMIVQA / NLPCC 2024 MMIVQA：中文医学教学视频 QA（1,228 训练视频，来自 YouTube 中文医学频道）。
  - M³-Med、MedFrameQA 等医学视频 QA 基准。

---

## 3. 阶段二：排序 / 筛选（Rank & Filter）

### 3.1 画质 / 美学评分

| Repo | 体量/许可 | 能力 | 备注 |
|---|---|---|---|
| [VQAssessment/DOVER](https://github.com/VQAssessment/DOVER) | 543★ | ICCV 2023 无参考视频质量（美学+技术分离），DOVER-Mobile CPU 版 | 含 FAST-VQA/FasterVQA 权重 |
| [Q-Future/Q-Align](https://github.com/Q-Future/Q-Align) | 643★ | ICML 2024 LMM 打分（IQA/IAA/VQA 统一的 OneAlign） | 适合做可解释打分 |
| pyiqa | 开源工具包 | MUSIQ、CLIP-IQA、NIQE、MANIQA 等 | 逐帧质量均值；FFmpeg `blurdetect/freezedetect` 可做零成本预筛 |
| LAION improved-aesthetic-predictor | 开源 | 帧美学分（Open-Sora 管线用） | 对 GUI 截图参考意义有限 |

### 3.2 视频-文本相关性与通用清洗算子

- **Data-Juicer（[datajuicer/data-juicer](https://github.com/datajuicer/data-juicer)，Apache-2.0，7.3k★）**：
  200+ 算子覆盖 text/image/audio/video；视频相关（2026-12 文档实测存在）：
  - filter：`video_aesthetics_filter`、`video_duration_filter`、`video_resolution_filter`、
    `video_aspect_ratio_filter`、`video_frames_text_similarity_filter`、`video_motion_score_filter`
    （及 `_ptlflow` / `_raft` 变体）、`video_nsfw_filter`、`video_ocr_area_ratio_filter`、
    `video_watermark_filter`、`video_tagging_from_frames_filter`、`video_face_ratio_filter`；
  - mapper：`video_split_by_scene_mapper`、`video_split_by_duration_mapper`、
    `video_split_by_key_frame_mapper`、`video_extract_frames_mapper`、
    `video_captioning_from_frames_mapper`、`video_captioning_from_video_mapper`、
    `video_captioning_from_audio_mapper`、`video_captioning_from_vlm_mapper`、
    `video_tagging_from_frames_mapper`、`video_face_blur_mapper`、`video_remove_watermark_mapper`；
  - 去重：`video_deduplicator`（论文中列出）。
  - 优势：YAML recipe 可版本化、Ray 分布式、算子可热插拔——适合把本研究的前处理流程固化成 recipe。
- **NVIDIA NeMo Curator（[NVIDIA-NeMo/Curator](https://github.com/NVIDIA-NeMo/Curator)，Apache-2.0，1.9k★）**：
  视频 curation 阶段：按固定步长/场景切分（含 TransNetV2）→ H.264 编码 → motion/aesthetic filter →
  抽帧 → Cosmos-Embed1 clip embedding → captioning + preview → semantic/pairwise 去重 →
  `ClipWriterStage` 写元数据；基于 Ray/Xenna。面向 GPU 大规模训练数据。
- **NVIDIA Cosmos Curator（[nvidia-cosmos/cosmos-curate](https://github.com/nvidia-cosmos/cosmos-curate)）**：
  Cosmos 系列视频数据管线（shot-aware 切分、GPU 转码、过滤、caption、语义去重、分片）；
  同样偏 Physical AI 训练数据，容器化部署。
- **Open-Sora（[hpcaitech/Open-Sora](https://github.com/hpcaitech/Open-Sora)，Apache-2.0，30k★）**：
  `tools/data` v1.1 管线：PySceneCut 切镜头 → 美学分 / 光流(UniMatch) / OCR(DBNet++ via MMOCR) 过滤 →
  PLLaVA/GPT-4V caption → 管理 CSV。代码短、可读，适合当"参考实现"改写。

### 3.3 GUI/CUA 专用筛选（关键差异化）

- **ScreenFilter（VideoAgentTrek，ICLR 2026）**：YOLOv8x 光标检测器（15k 合成图训练），1–2 fps
  抽帧，保留"≥80% 帧含光标 且 ≥6 s"的片段，2 s 合并间隔；10,000 小时 → 7,377 小时 GUI 片段。
  论文宣称开源，但 2026-12-16 检索**未找到公开 repo**，需要自行复现（思路简单：
  光标检测/帧差/OCR 密度 + 时长规则）。
- **GUI-Narrator（[showlab/GUI-Narrator](https://github.com/showlab/GUI-Narrator)）**：光标检测
  → 关键帧定位 → 动作描述（Action/Element/Source/Destination/Purpose），自带 Act2Cap 基准
  （10,866 video-caption pairs）。可直接用作"GUI 视频片段/关键帧/动作"打分与抽取的基础。
- **自定义 VLM judge**：用 `Qwen3-VL` / `InternVL` 对候选视频按维度 1–5 打分（是否屏幕共享、
  光标是否可见、是否目标软件、是否步骤化教程、旁白/字幕质量、文字可读性、是否可生成任务、
  合规风险）。打分 prompt 与结果入 manifest，便于人工复核与消融。
- **去重**：视频/片段 embedding 相似度（Cosmos-Embed1、CLIP/InternVideo）、pHash、标题/URL 归一化。

> **不要直接拿生成式视频的过滤阈值**：`video_ocr_area_ratio_filter`、`video_aesthetics_filter`、
> `video_motion_score_filter` 会把绝大多数 GUI 教程筛掉（文字多、画面静态、美学分低）。
> 对 GUI 视频保留它们只用于"质量下限"（如排除纯黑屏/过度压缩/花屏），而非"去文字"。

---

## 4. 阶段三：处理视频为模型可理解的形式

### 4.1 切分 / 抽帧 / 解码

| 工具 | 能力 | 备注 |
|---|---|---|
| [PySceneDetect](https://github.com/Breakthrough/PySceneDetect)（BSD-3，5.8k★） | 基于内容/阈值/自适应检测镜头切分，CLI+API | 改编过的教程视频切分够用；屏幕录制通常无镜头切换 |
| [TransNetV2](https://github.com/soCzech/TransNetV2) | 深度镜头边界检测 SOTA（硬切+渐变） | 原版 TF，另有 PyTorch 复现 `transnetv2-pytorch` |
| FFmpeg / PyAV / [decord](https://github.com/dmlc/decord) | 解码、抽帧、转码 | 基础层 |
| GUI-Narrator / Video2Action 思路 | 按"动作事件"（光标移动/点击/键入）分段，而非按镜头分段 | 对屏幕录制更合适：2–5 fps 采样 + 光标检测 + 关键帧 |

### 4.2 语音 → 文本（ASR / 字幕）

| 工具 | 体量/许可 | 能力 | 备注 |
|---|---|---|---|
| [openai/whisper](https://github.com/openai/whisper) | 115k★ / MIT | 多语种 ASR | 基准 |
| [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | 27.6k★ / MIT | CTranslate2 加速，快 4x+ | 生产首选 |
| [m-bain/whisperX](https://github.com/m-bain/whisperX) | 26.9k★ / BSD-2 | 词级时间戳 + 说话人分离 | 做时间对齐/片段定位很有用 |
| [modelscope/FunASR](https://github.com/modelscope/FunASR) | 开源 | Paraformer、VAD、标点、中文强 | 中文医学/软件教程优先试 |
| [WEIFENG2333/VideoCaptioner](https://github.com/WEIFENG2333/VideoCaptioner) | 16.8k★ / GPL-3.0 | faster-whisper/whisper-cpp 等 ASR → LLM 断句/纠错/翻译 → 字幕合成，CLI+GUI | 一站式字幕工具，可直接给教程视频生成字幕；术语表可加医学词汇 |

### 4.3 屏幕文字 / 硬字幕 OCR

- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR)（Apache-2.0）：中英文检测+识别，中文场景首选；
  屏幕文字（菜单/对话框/数值/软件名）是 CUA 任务理解的关键信号。
- [RapidOCR](https://github.com/RapidAI/RapidOCR)：ONNX 轻量部署。
- [YaoFANGUK/video-subtitle-extractor](https://github.com/YaoFANGUK/video-subtitle-extractor)（VSE）：
  硬字幕检测+OCR→SRT，多语言、按区域去重；适合烧录字幕的教程视频。

### 4.4 视频理解 / 字幕生成（VLM）

| 模型/工具 | 体量/许可 | 说明 |
|---|---|---|
| [QwenLM/Qwen3-VL](https://github.com/QwenLM/Qwen3-VL) | 20.3k★ / Apache-2.0 | 2B/4B/8B/32B + MoE 30B-A3B/235B-A22B；原生 256K 上下文、长视频秒级时间定位、GUI agent 能力（OSWorld）——**首选主力** |
| [OpenGVLab/InternVL](https://github.com/OpenGVLab/InternVL) | 10.2k★ / MIT | 多模态理解，可替代 |
| [DAMO-NLP-SG/VideoLLaMA3](https://github.com/DAMO-NLP-SG/VideoLLaMA3) | 1.2k★ / Apache-2.0 | 视频理解专用模型 |
| Data-Juicer captioning mappers | Apache-2.0 | 把 `video_captioning_from_vlm_mapper` 等直接接入 YAML 管线（支持 Qwen 系列） |
| [HKUDS/VideoRAG](https://github.com/HKUDS/VideoRAG) | 3.6k★ | 长视频语料级索引 + 检索问答 |

### 4.5 GUI 视频 → 动作/步骤结构化（最贴近 CUA benchmark 构建）

| Repo/工作 | 体量 | 产出 | 说明 |
|---|---|---|---|
| [showlab/GUI-Narrator](https://github.com/showlab/GUI-Narrator) | ACM MM 2025 | Act2Cap（10,866 段 video-caption），光标检测器 + 两阶段 VLM | 关键帧时间定位 + 动作叙述 `Action/Element/Source/Destination/Purpose`；插件式可接 GPT-4o 或开源 Qwen2VL-2B |
| [showlab/VideoGUI](https://github.com/showlab/VideoGUI) | NeurIPS 2024 D&B | 178 tasks / 463 subtasks / 2.7K action 标注 | **任务定义与分层标注格式**（high-level planning / mid-level planning / atomic action execution）可直接对齐 cua-bench task spec |
| [GUI-World](https://gui-world.github.io/) | 12k 视频 / 100k query | 6 场景 GUI 视频理解数据集 + GUI-Vid | 数据格式/题型参考 |
| [TongUI-agent/TongUI-agent](https://github.com/TongUI-agent/TongUI-agent) | 117★ / AAAI 2026 | GUI-Net-1M 轨迹数据 + Qwen2.5-VL 微调模型 | 教程爬取（YouTube API/Bilibili/TikTok）→ ASR/caption → 显著帧抽取 → zero-shot agent 生成轨迹 → 过滤 |
| [showlab/Demo2Tutorial](https://github.com/showlab/Demo2Tutorial) | CVPR 2026 | 屏幕录制 + 底层操作日志 → 图文教程 | 依赖有操作日志的录制，不是纯视频；思路可借鉴（Action Parser/Step Planner） |
| VideoAgentTrek / Video2Action | ICLR 2026（论文） | 逆动力学：动作事件定位 + click 坐标/键入文本参数抽取；39k YouTube → 1.52M steps | 纯视频→结构化轨迹最强参考；**宣称开源 ScreenFilter/Video2Action，但未检索到 repo，需复现** |
| AgentTrek（xlang-ai） | ICLR 2025 | 文本教程 → VLM agent 回放生成轨迹 | 视频版上游可参考（教程文本→任务 spec） |

**建议的统一中间表示（manifest JSON）**：`video_id/source_url/license/…` → `segments[]`（起止时间、
关键帧、镜头/动作类型、OCR 文本、ASR 文本、VLM caption、动作叙述、confidence）→ `scores{}`（画质、
GUI 相关性、软件匹配、可任务化、安全/合规）→ `embedding` / `dedup_key`。这与仓库现有
`manifests/*.json` 的 provenance 风格一致，便于后续编译为 cua-bench 任务。

---

## 5. 针对 LifeScience-Med CUABench 的推荐落地组合

**v0（几百条视频，CPU/少量 GPU 即可）：**

1. **搜索**：Python 脚本，基于 `yt-dlp` `ytsearch:`（+ 可选的 YouTube Data API key / B 站搜索），
   按"生命科学软件 × 教程/工作流/操作"生成查询模板，落 `manifests/video_candidates.json`
   （保留 URL/标题/频道/时长/字幕/许可信息）。同时收录 GUI-World、VideoGUI、GUI-Net-1M 等
   现成开源 GUI 视频，减少冷启动。
2. **排序**：规则预筛（时长、分辨率、语言、是否有字幕/旁白）→ 光标/GUI 检测（复现 ScreenFilter：
   YOLO 光标检测 + ≥80% 帧含光标 + 最短 6 s；或 VLM 抽帧 yes/no 判定）→ Qwen3-VL 多维度打分 →
   可选 DOVER/pyiqa 画质分 → 去重 → 人工抽检 Top-K。
3. **处理**：`PySceneDetect` 做初步切分（屏幕录制改按动作事件切分）→ `faster-whisper`/`FunASR`
   转写（带时间戳）→ `PaddleOCR` 抽屏幕文字 → `Qwen3-VL` 生成片段 caption 与动作叙述
   （对齐 GUI-Narrator 模板）→ 输出 manifest JSON，后续接任务编译（VideoGUI 风格分层：
   goal / subtasks / atomic actions）。
4. **工程化**：把上述步骤写成 `Data-Juicer` recipe（`video_split_by_scene_mapper` →
   `video_captioning_from_vlm_mapper` → 自定义 GUI filter 算子 → `video_deduplicator`），
   或用纯 Python 包一层即可；先不要上 NeMo/Cosmos Curator（GPU/Ray/K8s 依赖重）。

**避坑：**

- 版权/ToS：YouTube 下载受平台条款限制；JoVE、MedTube、VuMedi 等多为付费/版权内容；
  手术/临床视频涉及患者隐私（PHI）。建议优先 CC-BY/机构授权/自录屏，或在 benchmark 中只存
  "URL + 时间戳 + 元数据"而不再分发原视频，并记录 license 字段。
- 医疗内容审核：手术/临床画面需 NSFW/敏感内容过滤与伦理审查（Data-Juicer `video_nsfw_filter`、
  自定义医学安全 rubric）。
- 区分两类视频：**软件 GUI 教程视频**（可直接转 CUA 任务）vs **临床/实验操作视频**（更适合
  医学视频 QA/多模态理解基准，不是桌面 CUA）。前者才是本仓库主线任务（ImageJ、ChimeraX、
  PyMOL、Cytoscape、IGV、OpenEMR、OHIF 等）对应的视频源。
- 中文字幕/术语：医学词汇建议给 Whisper/FunASR 加 prompt 热词；OCR 用 PaddleOCR 中文模型。
- 模型许可：Qwen3-VL/InternVL/VideoLLaMA3 许可较宽松；VideoCaptioner 为 GPL-3.0（仅作工具调用
  一般无碍，但不要拷代码进仓库）。

---

## 6. 参考链接汇总

- Data-Juicer: https://github.com/datajuicer/data-juicer ；文档 https://datajuicer.github.io/data-juicer/
- NeMo Curator Video: https://docs.nvidia.com/nemo/curator/latest/get-started/video.html
- Cosmos Curator: https://github.com/nvidia-cosmos/cosmos-curate
- Open-Sora: https://github.com/hpcaitech/Open-Sora
- yt-dlp: https://github.com/yt-dlp/yt-dlp
- WISE: https://gitlab.com/vgg/wise/wise ；论文 arXiv:2602.12819
- SentrySearch: https://github.com/ssrajadh/sentrysearch
- VidXP: https://github.com/grayhatdevelopers/vidxp
- VideoRAG: https://github.com/HKUDS/VideoRAG
- DOVER: https://github.com/VQAssessment/DOVER
- Q-Align: https://github.com/Q-Future/Q-Align
- PySceneDetect: https://github.com/Breakthrough/PySceneDetect
- TransNetV2: https://github.com/soCzech/TransNetV2
- Whisper: https://github.com/openai/whisper ；faster-whisper: https://github.com/SYSTRAN/faster-whisper ；
  WhisperX: https://github.com/m-bain/whisperX ；FunASR: https://github.com/modelscope/FunASR
- VideoCaptioner: https://github.com/WEIFENG2333/VideoCaptioner
- PaddleOCR: https://github.com/PaddlePaddle/PaddleOCR ；VSE: https://github.com/YaoFANGUK/video-subtitle-extractor
- Qwen3-VL: https://github.com/QwenLM/Qwen3-VL ；InternVL: https://github.com/OpenGVLab/InternVL ；
  VideoLLaMA3: https://github.com/DAMO-NLP-SG/VideoLLaMA3
- GUI-Narrator: https://github.com/showlab/GUI-Narrator ；VideoGUI: https://github.com/showlab/VideoGUI ；
  GUI-World: https://gui-world.github.io/ ；TongUI: https://github.com/TongUI-agent/TongUI-agent ；
  Demo2Tutorial: https://github.com/showlab/Demo2Tutorial
- VideoAgentTrek (arXiv:2510.19488, ICLR 2026)；AgentTrek (arXiv:2412.09605)
- SurgPub-Video: https://github.com/Yaoqian-Li/SurgPub-Video ；MedGen/MedVideoCap-55K (arXiv:2507.05675)；
  CMIVQA: https://cmivqa.github.io/