#!/usr/bin/env python3
"""Generate polished release figures from the current strict GUI-only benchmark snapshot."""
from __future__ import annotations
import csv, json, statistics as st
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT/'evaluation'/'results'
FIG = ROOT/'docs'/'video_paper'/'figures'
FIG.mkdir(parents=True, exist_ok=True)
FONT_R = '/System/Library/Fonts/Supplemental/Arial.ttf'
FONT_B = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
BG=(248,250,253); INK=(24,31,48); MUTED=(96,107,130); PANEL=(255,255,255); GRID=(222,228,240)
COLORS={'imagej':(63,135,242),'igv':(146,98,232),'qupath':(46,176,125),'pymol':(240,150,54),'gimp':(224,93,112),'flagship':(34,45,65)}

def font(size, bold=False):
    try: return ImageFont.truetype(FONT_B if bold else FONT_R, size)
    except Exception: return ImageFont.load_default()

def rounded(d, box, r, fill, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)

def family_of(slug, path_summary=None):
    if slug in ('imagej-fluor-batch-report',): return 'imagej'
    if slug in ('qupath-ihc-full-workflow',): return 'qupath'
    if 'imagej' in slug or 'fiji' in slug: return 'imagej'
    if 'igv' in slug: return 'igv'
    if 'qupath' in slug: return 'qupath'
    if 'pymol' in slug: return 'pymol'
    if 'gimp' in slug: return 'gimp'
    return 'flagship'

def main():
    oracle=json.loads((RES/'video_bio_oracle.json').read_text())
    bench=json.loads((RES/'video_bio_benchmark.json').read_text())
    cands=[json.loads(l) for l in open(ROOT/'manifests'/'task_candidates.jsonl')]
    o_by={r['task']:r for r in oracle['results']}; b_by={r['task']:r for r in bench['results']}
    fam_counts={}
    for c in cands:
        slug=c['cua_task_slug']; fam=family_of(slug); fam_counts[fam]=fam_counts.get(fam,0)+1
    # ---------- Pipeline figure ----------
    W,H=1800,520; im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im)
    d.rectangle([0,0,W,8],fill=(63,135,242))
    d.text((50,28),'Video-to-Task Pipeline — PALLA-style, artifact-first',font=font(36,True),fill=INK)
    d.text((52,78),'9 public Bilibili tutorials  →  structured manifests  →  20 strict GUI-only native cua-bench tasks',font=font(20),fill=MUTED)
    n_eval0=int(bench.get('n_evaluated',8)); n_ip0=int(bench.get('n_in_progress',max(0,20-n_eval0)))
    is_final=bench.get('status') in ('final','complete') and n_ip0==0 and n_eval0>=20
    snap_stage=(f'{n_eval0}/20','benchmark complete',f"3h cap · mean {float(bench.get('mean_reward') or 0):.3f}") if is_final else (f'{n_eval0}/20','benchmark snapshot','3h cap · in progress')
    stages=[('9','videos','118 min local analysis'),('20','segments','60 evidence keyframes'),('20','task candidates','JSONL provenance'),('20','native tasks','5 GUI families + Calc/Writer'),('20/20','Oracle = 1.0','real runc sandbox'),snap_stage]
    bw,bh,gap=245,220,28; x0=48; y0=160
    for i,(big,mid,small) in enumerate(stages):
        x=x0+i*(bw+gap)
        rounded(d,[x,y0,x+bw,y0+bh],18,PANEL,outline=(206,216,234),width=2)
        col=(46,160,110) if i==4 else ((240,150,54) if i==5 else (63,135,242))
        d.text((x+18,y0+16),big,font=font(48,True),fill=col)
        d.text((x+18,y0+88),mid,font=font(21,True),fill=INK)
        d.text((x+18,y0+124),small[:22],font=font(15),fill=MUTED)
        if len(small)>22:
            words=small.split(); line=''; yy=y0+146
            for w in words:
                test=(line+' '+w).strip()
                if d.textlength(test,font=font(14))<=bw-30: line=test
                else: d.text((x+18,yy),line,font=font(14),fill=MUTED); yy+=18; line=w
            if line: d.text((x+18,yy),line,font=font(14),fill=MUTED)
        if i<len(stages)-1:
            ax=x+bw+3; cy=y0+bh//2
            d.line([(ax,cy),(ax+gap-8,cy)],fill=(140,154,180),width=5)
            d.polygon([(ax+gap-8,cy-9),(ax+gap+2,cy),(ax+gap-8,cy+9)],fill=(140,154,180))
    d.text((50,420),'Strict GUI-only environment: lifesci-gui:1.6 removes terminal emulators, terminal launchers and run dialogs; a per-task setup watcher flags any terminal process (reward 0).',font=font(18),fill=MUTED)
    d.text((50,450),'Inputs are deterministic synthetic/open assets; pre-parsed VCF/PDB reference tables keep script-heavy statistics inside Calc/Writer and native GUI apps.',font=font(18),fill=MUTED)
    im.save(FIG/'pipeline_figure.png')

    # ---------- Portfolio figure ----------
    W,H=1600,620; im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im)
    d.rectangle([0,0,W,8],fill=(146,98,232))
    d.text((50,26),'Task Portfolio by Application Family',font=font(36,True),fill=INK)
    d.text((52,76),'20 tasks: 18 new video-derived packages + 2 flagship multi-application tasks',font=font(19),fill=MUTED)
    order=[('imagej','ImageJ / Fiji',COLORS['imagej']),('igv','IGV',COLORS['igv']),('qupath','QuPath 0.6.0',COLORS['qupath']),('pymol','PyMOL',COLORS['pymol']),('gimp','GIMP 2.10',COLORS['gimp'])]
    maxc=max(fam_counts.values()) if fam_counts else 1
    y=150
    for key,label,col in order:
        v=fam_counts.get(key,0)
        d.text((56,y),label,font=font(22,True),fill=INK)
        track_w=760; bw=int(track_w*v/maxc)
        rounded(d,[360,y-2,360+track_w,y+30],8,(230,235,244))
        rounded(d,[360,y-2,360+bw,y+30],8,col)
        d.text((360+bw+14,y-2),str(v),font=font(23,True),fill=INK)
        y+=66
    # application chips right panel
    rounded(d,[1210,145,1550,520],22,PANEL,outline=(210,220,238),width=2)
    d.text((1236,168),'Native Applications',font=font(22,True),fill=INK)
    chips=['ImageJ / Fiji','IGV','QuPath 0.6.0','PyMOL','GIMP 2.10','LibreOffice Calc','LibreOffice Writer','XFCE desktop']
    cy=218
    for ch in chips:
        w=int(d.textlength(ch,font=font(17,True)))+28
        rounded(d,[1236,cy,1236+w,cy+34],10,(237,242,252),outline=(196,210,235))
        d.text((1250,cy+6),ch,font=font(17,True),fill=(44,66,112))
        cy+=44
    d.text((56,540),'Strict GUI-only   ·   privileged native-state checkers   ·   68 offline tests   ·   real-sandbox Oracle 20/20 reward=1.0',font=font(19),fill=MUTED)
    im.save(FIG/'portfolio_figure.png')

    # ---------- Oracle runtime figure ----------
    olist=sorted(oracle['results'], key=lambda r: float(r.get('seconds') or 0))
    W,H=1600,880; im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im)
    d.rectangle([0,0,W,8],fill=(46,176,125))
    d.text((50,24),'Real-Sandbox Oracle Runtimes (reward = 1.0 on all 20 tasks)',font=font(34,True),fill=INK)
    d.text((52,72),'Fresh local runc containers, image lifesci-gui:1.6; 20/20 tasks passed their native checkers',font=font(19),fill=MUTED)
    maxs=max(float(r['seconds']) for r in olist); y=132; x0=560; tw=820
    for r in olist:
        slug=r['task']; sec=float(r.get('seconds') or 0); fam=family_of(slug); col=COLORS.get(fam,COLORS['flagship'])
        label=slug if len(slug)<=34 else slug[:33]+'…'
        d.text((46,y),label,font=font(17),fill=INK)
        bw=max(4,int(tw*sec/maxs))
        rounded(d,[x0,y,x0+bw,y+22],6,col)
        d.text((x0+bw+10,y-1),f'{sec:.1f}s',font=font(16,True),fill=INK)
        y+=34
    im.save(FIG/'oracle_runtimes.png')

    # ---------- Benchmark snapshot chart ----------
    W,H=1800,1240; im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im)
    d.rectangle([0,0,W,8],fill=(240,150,54))
    n_eval=bench.get('n_evaluated',8); n_ip=bench.get('n_in_progress',12)
    is_final=bench.get('status') in ('final','complete') and n_ip==0 and n_eval>=20
    n_pass=int(bench.get('n_passed',0)); n_nz=int(bench.get('n_nonzero',sum(1 for r in bench['results'] if (r.get('reward') or 0)>0)))
    title_txt='Strict GUI-Only Benchmark — cua-agent + deepseek' + ('' if is_final else ' (preliminary snapshot)')
    d.text((60,28),title_txt,font=font(36,True),fill=INK)
    if is_final:
        sub=f"20 tasks · 3 h wall-clock cap per task · unlimited steps · all {n_eval}/20 evaluated · mean reward {bench.get('mean_reward',0):.3f} · {n_nz} with partial credit · {n_pass} full passes"
    else:
        sub=f"20 tasks · 3 h wall-clock cap per task · unlimited steps · snapshot: {n_eval}/20 evaluated · mean reward {bench.get('mean_reward',0):.3f} · 0 full pass · {n_ip} remaining/retry"
    d.text((62,84),sub,font=font(21),fill=MUTED)
    left,right,top,bottom=500,130,155,105; plot_w=W-left-right
    row_h=(H-top-bottom)//max(len(bench['results']),1)
    for frac in (0,0.25,0.5,0.75,1.0):
        x=left+int(frac*plot_w)
        d.line([(x,top-10),(x,H-bottom)],fill=GRID if frac not in (0,) else (180,190,210),width=2 if frac in (0,1.0) else 1)
        d.text((x-14,H-bottom+10),f'{frac:.2f}',font=font(16),fill=MUTED)
    d.text((left+plot_w//2-80,H-bottom+42),'Task reward (0–1)',font=font(19),fill=MUTED)
    for i,r in enumerate(bench['results']):
        slug=r['task']; state=r.get('evaluation_state','evaluated'); reward=r.get('reward'); y=top+i*row_h; bh=max(18,row_h-10)
        label=slug if len(slug)<=36 else slug[:35]+'…'
        d.text((24,y+(bh-20)//2),label,font=font(18),fill=INK)
        rounded(d,[left,y,left+plot_w,y+bh],6,(228,233,242))
        if state=='evaluated' and reward is not None:
            val=float(reward); bw=max(3,int(val*plot_w)); col=(52,170,110) if val>=0.999 else ((224,93,112) if val==0 else (240,150,54))
            rounded(d,[left,y,left+bw,y+bh],6,col)
            txt=f'{val:.3f}  ({float(r.get("seconds") or 0):.0f}s)' if is_final else f'{val:.3f}  (evaluated, {float(r.get("seconds") or 0):.0f}s)'
            tx=left+bw+10 if bw<plot_w-260 else left+bw-240
            d.text((tx,y+(bh-20)//2),txt,font=font(16,True),fill=INK)
        elif state=='infra_retry':
            rounded(d,[left,y,left+160,y+bh],6,(150,160,178))
            d.text((left+170,y+(bh-20)//2),'infrastructure retry pending',font=font(16),fill=(96,107,130))
        else:
            rounded(d,[left,y,left+220,y+bh],6,(96,150,235))
            d.text((left+230,y+(bh-20)//2),'in progress (3 h cap)',font=font(16),fill=(70,98,150))
    footer_txt=('Final release evaluation: every row is a completed 3-hour run under the strict GUI-only image; Oracle baseline: 20/20 reward=1.0.' if is_final else 'Snapshot frozen for release: evaluated rows are completed 3-hour runs under the strict GUI-only image; remaining rows are in progress or awaiting infrastructure retry. Oracle baseline: 20/20 reward=1.0.')
    d.text((60,H-40),footer_txt,font=font(16),fill=MUTED)
    im.save(FIG/'benchmark_status.png')
    im.save(RES/'video_bio_benchmark_scores.png')
    # CSV
    with open(RES/'video_bio_benchmark_scores.csv','w',newline='') as f:
        w=csv.writer(f, lineterminator='\n'); w.writerow(['task','agent_reward','evaluation_state','status','seconds','oracle_reward','oracle_run_id'])
        for r in bench['results']:
            o=o_by.get(r['task'],{})
            w.writerow([r['task'],r.get('reward'),r.get('evaluation_state'),r.get('status'),r.get('seconds'),o.get('reward'),o.get('run_id')])
    print('figures generated', fam_counts, 'eval', n_eval)

if __name__=='__main__':
    main()
