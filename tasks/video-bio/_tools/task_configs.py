"""Shared configurations for 18 video-derived tasks (generated from local Bilibili videos)."""
IMAGEJ = {
 'video-imagej-cell-count': {
   'task_id': 'video-imagej-cell-count', 'variant': 'count', 'chart': False,
   'software': 'ImageJ/Fiji + LibreOffice Calc/Writer',
   'source': {'bvid': 'BV1W6CEY6E7q', 'title': 'ImageJ 细胞计数教程', 'url': 'https://www.bilibili.com/video/BV1W6CEY6E7q/', 't_start': 20, 't_end': 210},
   'title': 'ImageJ Cell Counting Report',
   'objective': 'Count cells in three fluorescence fields in ImageJ, save native Results CSV/ROI zip, and summarize in Calc/Writer.',
 },
 'video-imagej-intensity-area': {
   'task_id': 'video-imagej-intensity-area', 'variant': 'intensity', 'chart': True,
   'software': 'ImageJ/Fiji + LibreOffice Calc/Writer',
   'source': {'bvid': 'BV1Xi4y1e77Z', 'title': 'ImageJ 平均荧光强度与荧光面积分析', 'url': 'https://www.bilibili.com/video/BV1Xi4y1e77Z/', 't_start': 15, 't_end': 260},
   'title': 'ImageJ Fluorescence Intensity and Area Report',
   'objective': 'Measure thresholded area fraction and mean fluorescence intensity for three fields in ImageJ and build an ODS chart + Writer report.',
 },
 'video-imagej-roi-intensity': {
   'task_id': 'video-imagej-roi-intensity', 'variant': 'roi_intensity', 'chart': False,
   'software': 'ImageJ/Fiji + LibreOffice Calc/Writer',
   'source': {'bvid': 'BV1uNZDBNEkB', 'title': 'ImageJ 免疫荧光平均强度与绘图', 'url': 'https://www.bilibili.com/video/BV1uNZDBNEkB/', 't_start': 15, 't_end': 250},
   'title': 'ImageJ ROI Mean Intensity Report',
   'objective': 'Measure four rectangular ROI mean intensities in ImageJ with background subtraction and report them.',
 },
 'video-fiji-batch-threshold': {
   'task_id': 'video-fiji-batch-threshold', 'variant': 'batch', 'chart': False,
   'software': 'ImageJ/Fiji + LibreOffice Calc/Writer',
   'source': {'bvid': 'BV1ok4y1m7Ca', 'title': 'Fiji ImageJ 第4讲 批量处理图像', 'url': 'https://www.bilibili.com/video/BV1ok4y1m7Ca/', 't_start': 120, 't_end': 760},
   'title': 'Fiji Batch Particle Analysis Report',
   'objective': 'Batch-process eight images in ImageJ with Gaussian blur, Otsu threshold, watershed and particle analysis, then summarize.',
 },
 'video-imagej-scale-density': {
   'task_id': 'video-imagej-scale-density', 'variant': 'scale', 'chart': False,
   'software': 'ImageJ/Fiji + LibreOffice Calc/Writer',
   'source': {'bvid': 'BV1ok4y1m7Ca', 'title': 'Fiji ImageJ 第4讲 批量处理图像', 'url': 'https://www.bilibili.com/video/BV1ok4y1m7Ca/', 't_start': 380, 't_end': 700},
   'title': 'ImageJ Scale Calibration and Cell Density Report',
   'objective': 'Analyze four fields with different pixel scales in ImageJ and report calibrated mean area (um2) and density per mm2.',
 },
 'video-imagej-channel-ratio': {
   'task_id': 'video-imagej-channel-ratio', 'variant': 'ratio', 'chart': True,
   'software': 'ImageJ/Fiji + LibreOffice Calc/Writer',
   'source': {'bvid': 'BV1Xi4y1e77Z', 'title': 'ImageJ 平均荧光强度与荧光面积分析', 'url': 'https://www.bilibili.com/video/BV1Xi4y1e77Z/', 't_start': 80, 't_end': 240},
   'title': 'ImageJ Two-Channel Ratio Report',
   'objective': 'Segment C1 nuclei, measure C1 and C2 on the same ROIs in ImageJ, compute per-cell C2/C1 ratio and summarize.',
 },
 'video-imagej-colony-confluence': {
   'task_id': 'video-imagej-colony-confluence', 'variant': 'confluence', 'chart': False,
   'software': 'ImageJ/Fiji + LibreOffice Calc/Writer',
   'source': {'bvid': 'BV1ok4y1m7Ca', 'title': 'Fiji ImageJ 第4讲 批量处理图像', 'url': 'https://www.bilibili.com/video/BV1ok4y1m7Ca/', 't_start': 100, 't_end': 420},
   'title': 'ImageJ Colony Area Fraction Report',
   'objective': 'Measure colony area fraction and object count for five fields in ImageJ and summarize in Calc/Writer.',
 },
}

TASK_TEMPLATE = (
    "你是一名生物图像分析研究员。本任务取材自 Bilibili 教程「{source_title}」（{url}，约 {t_start}-{t_end}s），"
    "请使用 **ImageJ/Fiji 图形界面 + LibreOffice Calc/Writer** 完成以下流程。\n"
    "输入位于 /home/cua/data/：fields.csv 列出 Field,Image_C1,Image_C2,PixelSize_um,Group,QC_Status；images/ 下为对应 TIFF 图像；"
    "如存在 rois.csv，则列出 ROI_ID,Field,X,Y,Width,Height。QC_Status=fail 的视野必须排除。\n\n"
    "任务目标：{objective}\n\n"
    "ImageJ 流程（逐有效视野）：\n"
    "{methods}\n"
    "保存规范：\n"
    "- 每个有效视野将 ImageJ Results 保存为 /home/cua/out/imagej/<Field>_results.csv（保持 ImageJ 原生列名）。\n"
    "{roi_line}"
    "- /home/cua/out/summary.csv 与 /home/cua/out/summary.ods 的 Summary 工作表必须包含列：{cols}；每个视野/ROI 一行，数值与 ImageJ 结果一致；summary.ods 中至少要有计算列公式（如平均/比值/密度/面积比），{chart_line}\n"
    "- /home/cua/out/overlay.png：从第一个有效视野导出的带标题可视化预览图（至少 200x150）。\n"
    "- /home/cua/out/report.odt：英文 Writer 报告，含 Objective、Methods、Results、Conclusions 四个小节，一个包含汇总数据的真实表格，并嵌入 overlay.png 作为 Figure 1；报告数字必须与 summary.csv/ods 一致。\n"
    "所有交付物写到 /home/cua/out/。"
)

VARIANT_METHODS = {
 'count': '1. 打开图像并 Analyze > Set Scale（distance=1，known=PixelSize_um，unit=um）；Image > Type > 8-bit。\n2. Process > Filters > Gaussian Blur sigma=1.0；Image > Adjust > Threshold 选择 Otsu、Dark background 并转 Mask；Process > Binary > Watershed。\n3. Analyze > Set Measurements 勾选 Area、Mean gray value、Shape descriptors（Circularity）；Analyze > Analyze Particles：Size 1-1000 µm²、Circularity 0.30-1.00、Show=Nothing、勾选 Display results、Clear results、Add to Manager、Exclude on edges；保存 Results CSV 与 ROI Manager zip（/home/cua/out/imagej/<Field>_rois.zip）。',
 'batch': '对 8 个视野批量执行：Set Scale → 8-bit → Gaussian Blur sigma=1.0 → Otsu Dark threshold → Convert to Mask → Watershed → Analyze Particles（Size 1-1000 µm²，Circularity 0.30-1.00，Exclude on edges，Display results，Add to Manager），逐个保存 Results CSV 与 ROI zip（/home/cua/out/imagej/<Field>_rois.zip）。',
 'confluence': '1. Set Scale → 8-bit → Gaussian Blur sigma=1.0 → Threshold（Otsu，Dark background）→ Convert to Mask → Watershed。\n2. Analyze Particles：Size 1-1000 µm²，Circularity 0.30-1.00，Show=Nothing，勾选 Display results、Add to Manager、Exclude on edges；保存 Results CSV 与 ROI zip。\n3. 面积分数 = Results 中 Area 之和 / 图像物理总面积（Width*PixelSize_um × Height*PixelSize_um）。',
 'scale': '1. 每个视野必须使用自己的 PixelSize_um 设置 Analyze > Set Scale（注意 Field03/Field04 的像素尺寸不同）。\n2. 8-bit → Gaussian Blur sigma=1.0 → Otsu Dark → Convert to Mask → Watershed → Analyze Particles（Size 1-1000 µm²，Circularity 0.30-1.00，Exclude on edges）；保存 Results CSV 与 ROI zip。\n3. 平均面积为 Results Area 的均值（µm²）；密度 Density_per_mm2 = 对象数 / (Width*PixelSize_um/1000 × Height*PixelSize_um/1000)。',
 'intensity': '1. Set Scale → 8-bit → Process > Subtract Background（rolling=50）。\n2. Image > Adjust > Threshold 选择 Otsu、Dark background（保持阈值选区，不要 Convert to Mask）；Analyze > Set Measurements 勾选 Area、Mean gray value、% area 和 Limit to threshold；Analyze > Measure。\n3. 保存单行 Results CSV；Area_Fraction = %Area / 100；Mean_Intensity 为 Measured Mean。',
 'roi_intensity': '1. 打开该视野，Set Scale（PixelSize_um），8-bit，Process > Subtract Background（rolling=50）。\n2. 按 rois.csv 给出的 X,Y,Width,Height 依次用矩形选区（makeRectangle 等价操作）建立 ROI 并加入 ROI Manager，按顺序保存 /home/cua/out/imagej/<Field>_rois.zip。\n3. Analyze > Set Measurements 勾选 Area、Mean gray value；依次选中每个 ROI 并 Measure，保存 Results CSV。',
 'ratio': '1. 打开 <Field>_C1.tif，Set Scale，8-bit，Subtract Background rolling=50，Gaussian Blur sigma=1.5，Otsu Dark 阈值，Convert to Mask，Watershed，Analyze Particles（Size 1-1000 µm²，Circularity 0.30-1.00，Exclude on edges，Add to Manager）；保存 ROI zip /home/cua/out/imagej/<Field>_rois.zip。\n2. 重新打开 <Field>_C1.tif，Set Scale，8-bit，Subtract Background rolling=50，Clear Results，Set Measurements Area、Mean，对同一组 ROI 顺序 Measure，保存 <Field>_C1.csv。\n3. 打开 <Field>_C2.tif 重复测量同一组 ROI，保存 <Field>_C2.csv。\n4. 每个细胞 Ratio = Mean_C2 / Mean_C1；汇总 Mean_Ratio 与样本标准差 SD_Ratio。',
}

def build_description(cfg):
    variant = cfg['variant']
    cols = {
        'count': 'Field,N_Objects,Mean_Area,Mean_Circ', 'batch': 'Field,N_Objects,Mean_Area,Mean_Circ',
        'confluence': 'Field,Area_Fraction,N_Objects', 'scale': 'Field,N_Objects,Mean_Area_um2,Density_per_mm2',
        'intensity': 'Field,Area_Fraction,Mean_Intensity', 'roi_intensity': 'ROI_ID,Field,Mean_Intensity,Area_um2',
        'ratio': 'Field,N_Cells,Mean_Ratio,SD_Ratio',
    }[variant]
    roi_line = '- ROI zip 保存到 /home/cua/out/imagej/<Field>_rois.zip（与 Results CSV 同目录）。\n' if variant in ('count','batch','confluence','scale','roi_intensity','ratio') else ''
    chart_line = '并在 Summary 工作表插入一个柱状图对象（标题可自定）。' if cfg.get('chart') else '不要求图表。'
    src = cfg['source']
    return TASK_TEMPLATE.format(source_title=src['title'], url=src['url'], t_start=src['t_start'], t_end=src['t_end'],
        objective=cfg['objective'], methods=VARIANT_METHODS[variant], roi_line=roi_line, cols=cols, chart_line=chart_line)

IGV = {
 'video-igv-lead-locus': {
   'task_id': 'video-igv-lead-locus', 'variant': 'lead',
   'source': {'bvid': 'BV1RF411E7KM', 'title': '基因组可视化软件IGV的使用方法', 'url': 'https://www.bilibili.com/video/BV1RF411E7KM/', 't_start': 90, 't_end': 420},
   'software': 'IGV + LibreOffice Calc/Writer',
   'description': (
     "你是一名统计遗传学研究员。本任务取材自 Bilibili 教程「基因组可视化软件IGV的使用方法」（BV1RF411E7KM，https://www.bilibili.com/video/BV1RF411E7KM/）。\n"
     "输入位于 /home/cua/data/：genotypes.vcf（chr22 变异，多变体与样本基因型）、chr22.mini.fa 与 chr22.mini.fa.fai。\n"
     "任务：\n"
     "1. 在 Calc 中打开 /home/cua/data/variant_table.csv（已整理全部变异的 rsid,chrom,pos,ref,alt,info_af,info_dp,region,snp），按 info_af 降序、pos 升序排序，第一行即 lead 变异；把这一行写入 /home/cua/out/lead_variant.csv，表头为 rsid,chrom,pos,ref,alt,info_af,info_dp，仅 1 行数据。不要使用终端或脚本。\n"
     "2. 在 IGV 中加载本地基因组 /home/cua/data/chr22.mini.fa 与 /home/cua/data/genotypes.vcf，导航到 lead 变异附近（±1000 bp），保存快照 /home/cua/out/igv_review.png（至少 900x500）和会话 /home/cua/out/igv_session.xml（genome 含 chr22.mini.fa，locus 为包含 lead_pos 的 22:start-end 且区间不大于 3000bp，Resources 含 genotypes.vcf）。\n"
     "3. 在 LibreOffice Calc 中创建 /home/cua/out/summary.ods，工作表 Lead 含表头 rsid,chrom,pos,ref,alt,info_af,info_dp 和对应数据，并且至少有一个单元格使用公式。\n"
     "4. 在 Writer 中创建 /home/cua/out/report.odt（英文），含标题和 Objective、Methods、Results、Conclusions 四节，包含 lead 变异表格与 lead rsid/pos/AF，并嵌入 igv_review.png 作为 Figure 1。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
 'video-igv-region-summary': {
   'task_id': 'video-igv-region-summary', 'variant': 'region',
   'regions': [{'name':'Region1','start':36647140,'end':36653272}, {'name':'Region2','start':36653272,'end':36659404}, {'name':'Region3','start':36659404,'end':36665539}],
   'source': {'bvid': 'BV1WMsBzZEXT', 'title': '使用IGV可视化变异数据', 'url': 'https://www.bilibili.com/video/BV1WMsBzZEXT/', 't_start': 120, 't_end': 620},
   'software': 'IGV + LibreOffice Calc/Writer',
   'description': (
     "你是一名基因组数据分析员。本任务取材自 Bilibili 教程「使用IGV可视化变异数据」（BV1WMsBzZEXT，https://www.bilibili.com/video/BV1WMsBzZEXT/）。\n"
     "输入位于 /home/cua/data/：genotypes.vcf、chr22.mini.fa 与 chr22.mini.fa.fai。\n"
     "将 chr22 变异划分为三个固定区间（起始坐标包含、结束坐标不包含）：Region1 22:36647140-36653272，Region2 22:36653272-36659404，Region3 22:36659404-36665539。\n"
     "1. 在 Calc 中打开 /home/cua/data/variant_table.csv（含 region、snp=1/0、info_af 列）；使用 COUNTIF/COUNTIFS/SUMIF/AVERAGEIF 等 Calc 公式或筛选，计算三个区间的 N_Variants、N_SNP、N_INDEL（=N_Variants-N_SNP）和 Mean_AF（info_af 列平均，保留 4 位），写出 /home/cua/out/region_summary.csv，表头为 Region,Start,End,N_Variants,N_SNP,N_INDEL,Mean_AF，三行按 Region1..3。不要使用终端或脚本。\n"
     "2. 在 IGV 中加载 chr22.mini.fa 与 genotypes.vcf，导航到 Region1 区间，保存快照 /home/cua/out/region_review.png（至少 900x500）和会话 /home/cua/out/region_session.xml（genome 含 chr22.mini.fa，locus 覆盖 Region1，Resources 含 genotypes.vcf）。\n"
     "3. 在 Calc 中创建 /home/cua/out/region_stats.ods，工作表 Regions 含上述表头和三行数据，至少有一个公式单元格，并插入柱状图对象。\n"
     "4. 在 Writer 中创建 /home/cua/out/report.odt（英文），含标题和 Objective、Methods、Results、Conclusions，包含区间汇总表格、三个区间数值，并嵌入 region_review.png 作为 Figure 1。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
 'video-igv-multi-locus-panel': {
   'task_id': 'video-igv-multi-locus-panel', 'variant': 'panel',
   'source': {'bvid': 'BV16J411s7Gf', 'title': 'IGV导出SVG文件后期美化', 'url': 'https://www.bilibili.com/video/BV16J411s7Gf/', 't_start': 120, 't_end': 650},
   'software': 'IGV + GIMP + LibreOffice Calc/Writer',
   'description': (
     "你是一名基因组可视化研究员。本任务取材自 Bilibili 教程「IGV导出svg文件后期美化」（BV16J411s7Gf，https://www.bilibili.com/video/BV16J411s7Gf/），将后期美化改用开源 GIMP 完成。\n"
     "输入位于 /home/cua/data/：genotypes.vcf、chr22.mini.fa、chr22.mini.fa.fai。\n"
     "1. 读取 /home/cua/data/loci_targets.csv 中的坐标：Lead_Start=36654261、Lead_End=36656261、Min_Start=36647140、Min_End=36649140。在 IGV 中加载 chr22.mini.fa 与 genotypes.vcf：先导航到 22:<Lead_Start>-<Lead_End>，保存快照 /home/cua/out/locus_lead.png 和会话 /home/cua/out/locus_lead_session.xml；再导航到 22:<Min_Start>-<Min_End>，保存快照 /home/cua/out/locus_min.png 和会话 /home/cua/out/locus_min_session.xml。不要使用终端或脚本。\n"
     "2. 在 GIMP 中创建 1280x420 白色画布，背景层命名 Background；将 locus_lead.png 作为图层 Locus_Lead 放在 (15,45)，缩放到 610x350；将 locus_min.png 作为图层 Locus_Min 放在 (655,45)，缩放到 610x350；添加文字图层 Label_Lead（文字 'Lead variant locus'）和 Label_Min（文字 'First variant locus'）。保存分层 /home/cua/out/igv_panel.xcf 并导出 /home/cua/out/igv_panel.png。\n"
     "3. 在 Calc 中创建 /home/cua/out/summary.ods，工作表 Summary 表头为 Metric,Value，至少包含 Lead_Pos、Lead_Region、Min_Pos、Min_Region 四行及数值（Region 用 22:start-end 字符串），至少一个公式单元格。\n"
     "4. 在 Writer 中创建 /home/cua/out/report.odt（英文），含标题、Objective、Methods、Results、Conclusions，包含该汇总表和数值，并嵌入 igv_panel.png 作为 Figure 1。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
}


QUPATH = {
 'video-qupath-single-case': {
   'task_id': 'video-qupath-single-case', 'variant': 'single', 'images': ['Case01'], 'chart': False,
   'source': {'bvid': 'BV1z9JGzYEMd', 'title': 'QuPath 简介：病理图片分析的瑞士军刀', 'url': 'https://www.bilibili.com/video/BV1z9JGzYEMd/', 't_start': 120, 't_end': 620},
   'software': 'QuPath 0.6.0 + LibreOffice Calc/Writer',
   'objective': 'Run a full QuPath H-DAB IHC workflow on Case01 and report cell counts and DAB-positive percentage.',
   'description': (
     "你是一名数字病理研究员。本任务取材自 Bilibili 教程「QuPath 简介：病理图片分析的瑞士军刀」（BV1z9JGzYEMd，https://www.bilibili.com/video/BV1z9JGzYEMd/）。\n"
     "输入位于 /home/cua/data/：images/Case01.tif（960x720，0.5 µm/px 明场 H-DAB Ki67 图像）与 cases.csv（图像、CaseID、Tissue、Marker、PixelSize_um、qc_status、qc_reason）。\n"
     "1. 在 QuPath 0.6.0 中创建项目 /home/cua/out/qp_project/project.qpproj 并加入 Case01；将 Image type 设为 Brightfield (H-DAB)，使用默认 H-DAB 染色。\n"
     "2. 组织检测：Analyze > Tissue detection，Threshold=235，Requested pixel size=4.0 µm，Minimum area=2000 µm²，Max fill area=300 µm²，Single annotation 勾选，其余默认；将 annotation 类别设为 Tissue。\n"
     "3. 选中 Tissue 标注运行 Cell detection：Detection image=Optical density sum，Requested pixel size=0.5 µm，Background radius=8 µm，Median filter radius=0 µm，Sigma=1.5 µm，Minimum area=10 µm²，Maximum area=400 µm²，Threshold=0.1，Max background=2.0，Cell expansion=5 µm，Include cell nucleus、Smooth boundaries、Make measurements 均勾选。\n"
     "4. 分类：Nucleus: DAB OD mean >= 0.30 为 Positive，否则 Negative；保存项目使 data/<entryID>/summary.json 中 imageType 为 BRIGHTFIELD_H_DAB，annotationClassificationCounts 含 Tissue，detectionClassificationCounts 含 Positive/Negative 计数。\n"
     "5. 导出：Measure > Export measurements 到 /home/cua/out/exports/measurements.csv（Cells，至少含 Image、Classification、Nucleus: Area、Nucleus: DAB OD mean、Nucleus: Hematoxylin OD mean）；导出 Case01 对象 GeoJSON 到 /home/cua/out/exports/geojson/Case01.geojson（包含 Tissue annotation 与带 measurements 和 Positive/Negative 分类的 cells）。\n"
     "6. 在 Calc 中创建 /home/cua/out/summary.ods，工作表 Cases 表头 CaseID,Image,Tissue,Total_Cells,Positive_Cells,Negative_Cells,Positive_Pct,Mean_DAB_All,Mean_DAB_Positive,Mean_DAB_Negative（一行数据，至少一个公式单元格），并创建 QC 表记录该图像 QC 状态。\n"
     "7. 在 Writer 中创建 /home/cua/out/report.odt（英文），含 Objective、Methods、Results、Conclusions，含真实表格与关键数值。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
 'video-qupath-two-case': {
   'task_id': 'video-qupath-two-case', 'variant': 'two_case', 'images': ['Case02','Case03'], 'chart': True,
   'source': {'bvid': 'BV1z9JGzYEMd', 'title': 'QuPath 简介：病理图片分析的瑞士军刀', 'url': 'https://www.bilibili.com/video/BV1z9JGzYEMd/', 't_start': 300, 't_end': 800},
   'software': 'QuPath 0.6.0 + LibreOffice Calc/Writer',
   'objective': 'Analyze two IHC cases (Case02 and Case03) in QuPath, compare positive percentages and build a chart/report.',
   'description': (
     "你是一名数字病理研究员。本任务取材自 Bilibili 教程「QuPath 简介：病理图片分析的瑞士军刀」（BV1z9JGzYEMd，https://www.bilibili.com/video/BV1z9JGzYEMd/）。\n"
     "输入位于 /home/cua/data/：images/Case02.tif 与 images/Case03.tif（960x720，0.5 µm/px 明场 H-DAB Ki67）及 cases.csv。\n"
     "1. 在 QuPath 0.6.0 中创建项目 /home/cua/out/qp_project/project.qpproj 并加入两张图像；每张设为 Brightfield (H-DAB) 默认染色；按顺序执行 Tissue detection（Threshold=235，4.0 µm，min area=2000 µm²，max fill=300 µm²，single annotation），类别设为 Tissue；选中标注运行 Cell detection（Optical density sum，0.5 µm，background 8 µm，median 0，sigma 1.5 µm，min 10 µm²，max 400 µm²，threshold 0.1，max background 2.0，exclusion 不勾选，expansion 5 µm，include nuclei，smooth boundaries，make measurements）。\n"
     "2. 按 Nucleus: DAB OD mean >= 0.30 分类 Positive，否则 Negative；保存项目（确保各图像 summary.json 记录 imageType/类别计数）。\n"
     "3. 导出 /home/cua/out/exports/measurements.csv（Cells）与 /home/cua/out/exports/geojson/Case02.geojson、Case03.geojson（Tissue annotation + 带 measurements 的 Positive/Negative cells）。\n"
     "4. 创建 /home/cua/out/summary.ods：工作表 Cases 表头 CaseID,Image,Tissue,Total_Cells,Positive_Cells,Negative_Cells,Positive_Pct,Mean_DAB_All,Mean_DAB_Positive,Mean_DAB_Negative（两行，计算列使用公式），插入柱状图对象（标题自定）；另建 QC 表。\n"
     "5. 创建 /home/cua/out/report.odt（英文），含 Objective、Methods、Results、Conclusions，含病例比较表格、两病例阳性率/平均 DAB 数值。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
 'video-qupath-qc-exclusion': {
   'task_id': 'video-qupath-qc-exclusion', 'variant': 'qc', 'images': ['Case01','Case05'], 'chart': False,
   'source': {'bvid': 'BV1z9JGzYEMd', 'title': 'QuPath 简介：病理图片分析的瑞士军刀', 'url': 'https://www.bilibili.com/video/BV1z9JGzYEMd/', 't_start': 500, 't_end': 860},
   'software': 'QuPath 0.6.0 + LibreOffice Calc/Writer',
   'objective': 'Analyze Case01 in QuPath while excluding QC-fail empty field Case05, and document QC in Calc/Writer.',
   'description': (
     "你是一名数字病理研究员。本任务取材自 Bilibili 教程「QuPath 简介：病理图片分析的瑞士军刀」（BV1z9JGzYEMd，https://www.bilibili.com/video/BV1z9JGzYEMd/）。\n"
     "输入位于 /home/cua/data/：images/Case01.tif、images/Case05.tif 与 cases.csv；Case05 的 qc_status=fail、qc_reason=empty_field，必须排除出定量分析。\n"
     "1. 创建 QuPath 项目 /home/cua/out/qp_project/project.qpproj 并加入 Case01 与 Case05（项目必须包含两张图像）；对 Case01 设 Brightfield (H-DAB) 默认染色，运行 Tissue detection（threshold 235、4 µm、min area 2000 µm²、max fill 300 µm²、single annotation）→ 类别 Tissue → 选中标注运行 Cell detection（Optical density sum、0.5 µm、background 8、median 0、sigma 1.5、min 10 µm²、max 400 µm²、threshold 0.1、max background 2.0、expansion 5 µm、include nuclei、smooth boundaries、make measurements）；按 Nucleus: DAB OD mean >= 0.30 分 Positive/Negative；保存项目。Case05 不做细胞检测（无 Positive/Negative 检测对象）。\n"
     "2. 导出 /home/cua/out/exports/measurements.csv（仅 Case01 cells）与 /home/cua/out/exports/geojson/Case01.geojson（Tissue + 带 measurements 的 cells）。\n"
     "3. 创建 /home/cua/out/summary.ods：工作表 Cases 表头同上（仅 Case01 一行，至少一个公式单元格）；工作表 QC 表头 CaseID,Image,QC_Status,QC_Reason，列出 Case01 与 Case05，其中 Case05 为 P05,Case05,fail,empty_field。\n"
     "4. 创建 /home/cua/out/report.odt（英文），含 Objective、Methods、Results、Conclusions，表格与数值，并说明 Case05 因 empty_field 被 QC 排除。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
}


PYMOL = {
 'video-pymol-clean-1eve': {
   'task_id': 'video-pymol-clean-1eve', 'variant': 'clean', 'pdb': '1eve.pdb',
   'source': {'bvid': 'BV1JPV7e3EUu', 'title': 'AutoDock Vina + PyMOL 蛋白处理与可视化', 'url': 'https://www.bilibili.com/video/BV1JPV7e3EUu/', 't_start': 150, 't_end': 800},
   'software': 'PyMOL + LibreOffice Calc/Writer',
   'description': (
     "你是一名结构生物学研究员。本任务取材自 Bilibili 教程「AutoDock Vina + PyMOL 蛋白处理与可视化」（BV1JPV7e3EUu，https://www.bilibili.com/video/BV1JPV7e3EUu/）。\n"
     "输入：/home/cua/data/1eve.pdb（乙酰胆碱酯酶复合物晶体结构，含蛋白链 A、配体 E20、NAG 与结晶水）。\n"
     "1. 在 PyMOL 中加载 1eve.pdb，移除所有非蛋白原子（waters、配体及 HETATM）并仅保留 chain A 蛋白，保存 /home/cua/out/1eve_clean.pdb（只含 ATOM 行且仅 chain A）、白色背景 cartoon 渲染图 /home/cua/out/1eve_clean.png（至少 600x400）及会话 /home/cua/out/1eve_clean.pse。\n"
     "2. 输入 /home/cua/data/structure_stats_1eve.csv 给出参考统计（Atoms,Residues,Chains,Removed_Waters）；请在 Calc 中据其创建 /home/cua/out/summary.csv（表头 Metric,Value，四行）与 summary.ods。不要使用终端或脚本。\n"
     "3. 在 Calc 中创建 /home/cua/out/summary.ods，工作表 Summary 含同样表头与四行指标，至少一个公式单元格。\n"
     "4. 在 Writer 中创建 /home/cua/out/report.odt（英文），含 Objective、Methods、Results、Conclusions，包含指标表格与关键数字，并嵌入 1eve_clean.png 作为 Figure 1。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
 'video-pymol-pocket-1eve': {
   'task_id': 'video-pymol-pocket-1eve', 'variant': 'pocket', 'pdb': '1eve.pdb', 'ligand_resn': 'E20', 'cutoff': 5.0,
   'source': {'bvid': 'BV1JPV7e3EUu', 'title': 'AutoDock Vina + PyMOL 蛋白处理与可视化', 'url': 'https://www.bilibili.com/video/BV1JPV7e3EUu/', 't_start': 500, 't_end': 1200},
   'software': 'PyMOL + LibreOffice Calc/Writer',
   'description': (
     "你是一名结构生物学研究员。本任务取材自 Bilibili 教程「AutoDock Vina + PyMOL 蛋白处理与可视化」（BV1JPV7e3EUu，https://www.bilibili.com/video/BV1JPV7e3EUu/）。\n"
     "输入：/home/cua/data/1eve.pdb。请在 PyMOL 中分析配体 E20（chain A）周围的蛋白口袋残基，并生成可视化与报告。\n"
     "1. 输入 /home/cua/data/pocket_residues_1eve.csv 给出 chain A 中 E20 配体 5.0 Å 内的参考口袋残基表（Chain,ResName,ResNum,MinDistance_A）。在 Calc 中打开并整理为 /home/cua/out/pocket_residues.csv（保持表头、按 ResNum 升序、MinDistance_A 3 位小数）。不要使用终端或脚本。\n"
     "2. 在 PyMOL 中渲染配体与口袋视图，保存 /home/cua/out/pocket.png（至少 600x400，白底，显示 E20 stick 与口袋残基）及会话 /home/cua/out/pocket.pse。\n"
     "3. 在 Calc 中创建 /home/cua/out/summary.ods，工作表 Pocket 含上述 CSV 表头与全部残基行，并在 MinDistance_A 列使用公式（至少一个公式单元格）。\n"
     "4. 在 Writer 中创建 /home/cua/out/report.odt（英文），含 Objective、Methods、Results、Conclusions，包含口袋残基表格、残基数及前几个近邻残基，并嵌入 pocket.png 作为 Figure 1。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
 'video-pymol-pocket-1p5e': {
   'task_id': 'video-pymol-pocket-1p5e', 'variant': 'pocket', 'pdb': '1p5e.pdb', 'ligand_resn': 'TBS', 'cutoff': 5.0,
   'source': {'bvid': 'BV1JPV7e3EUu', 'title': 'AutoDock Vina + PyMOL 蛋白处理与可视化', 'url': 'https://www.bilibili.com/video/BV1JPV7e3EUu/', 't_start': 900, 't_end': 1600},
   'software': 'PyMOL + LibreOffice Calc/Writer',
   'description': (
     "你是一名结构生物学研究员。本任务取材自 Bilibili 教程「AutoDock Vina + PyMOL 蛋白处理与可视化」（BV1JPV7e3EUu，https://www.bilibili.com/video/BV1JPV7e3EUu/）。\n"
     "输入：/home/cua/data/1p5e.pdb（CDK2-配体复合物，多条链；仅分析 chain A）。请在 PyMOL 中分析 chain A 配体 TBS 周围的口袋残基。\n"
     "1. 输入 /home/cua/data/pocket_residues_1p5e.csv 给出 chain A 中 TBS 配体 5.0 Å 内的参考口袋残基表（Chain,ResName,ResNum,MinDistance_A）。在 Calc 中打开并整理为 /home/cua/out/pocket_residues.csv（保持表头、按 ResNum 升序、MinDistance_A 3 位小数）。不要使用终端或脚本。\n"
     "2. 在 PyMOL 中渲染 chain A 的 TBS 配体与口袋视图，保存 /home/cua/out/pocket.png（至少 600x400，白底）与 /home/cua/out/pocket.pse。\n"
     "3. 在 Calc 中创建 /home/cua/out/summary.ods，工作表 Pocket 含上述表头与全部残基行，MinDistance_A 使用公式（至少一个公式单元格）。\n"
     "4. 在 Writer 中创建 /home/cua/out/report.odt（英文），含 Objective、Methods、Results、Conclusions，包含口袋残基表格与关键数值，并嵌入 pocket.png 作为 Figure 1。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
}

GIMP = {
 'video-gimp-fluorescence-panel': {
   'task_id': 'video-gimp-fluorescence-panel', 'variant': 'panel',
   'source': {'bvid': 'BV1uNZDBNEkB', 'title': 'ImageJ 处理细胞免疫荧光数据计算平均荧光强度并进行绘图', 'url': 'https://www.bilibili.com/video/BV1uNZDBNEkB/', 't_start': 180, 't_end': 282},
   'software': 'GIMP + LibreOffice Calc/Writer',
   'description': (
     "你是一名细胞生物学研究员。本任务取材自 Bilibili 教程「ImageJ处理细胞免疫荧光数据计算平均荧光强度并进行绘图」（BV1uNZDBNEkB，https://www.bilibili.com/video/BV1uNZDBNEkB/），后期排版改为 GIMP 完成。\n"
     "输入位于 /home/cua/data/：images/Control.png、DrugA.png、DrugB.png、DrugC.png（160x160 荧光图）与 conditions.csv（Condition,Image,Mean_Signal,Positivity）。\n"
     "1. 在 GIMP 中新建 800x260 RGB 白色画布，背景层命名 Background；将四张图分别作为图层 Control_panel、DrugA_panel、DrugB_panel、DrugC_panel，缩放到 180x180，从左到右放在 x=10,205,400,595、y=55；在顶部添加文字图层 Label_Control、Label_DrugA、Label_DrugB、Label_DrugC，文字分别为 Control、DrugA、DrugB、DrugC。保存分层 /home/cua/out/fluorescence_panel.xcf（保留图层，不要先合并）并导出 /home/cua/out/fluorescence_panel.png。\n"
     "2. 在 Calc 中创建 /home/cua/out/summary.ods，工作表 Summary 表头为 Condition,Mean_Signal,Positivity,Signal_Norm，四行数据；Signal_Norm = Mean_Signal / Control 的 Mean_Signal，使用公式并保留 4 位小数；插入柱状图（标题 Mean Signal by Condition）。\n"
     "3. 写出 /home/cua/out/summary.csv（同上表头与值）。\n"
     "4. 在 Writer 中创建 /home/cua/out/report.odt（英文），含 Objective、Methods、Results、Conclusions，汇总表格与四个条件数值，并嵌入 fluorescence_panel.png 作为 Figure 1。\n"
     "所有交付物写到 /home/cua/out/。"
   )},
}
