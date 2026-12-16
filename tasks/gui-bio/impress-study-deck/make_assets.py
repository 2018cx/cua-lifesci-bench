#!/usr/bin/env python3
"""Prepare assets and expected results for impress-study-deck (pure stdlib)."""
import json, struct, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent

def png_chunk(tag, data):
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

def make_figure(path, w=1200, h=700):
    bars = [0.92, 0.55, 0.22, 0.70]
    cols = [(76, 114, 176), (221, 132, 82), (85, 168, 104), (196, 78, 82)]
    base_y = int(h * 0.88)
    rows = []
    for y in range(h):
        row = bytearray([0])
        for x in range(w):
            r = g = b = 248
            if y < int(h * 0.10):
                r, g, b = 40, 60, 90
            idx = x * 4 // w
            bx0 = int(w * (0.08 + idx * 0.22)); bx1 = bx0 + int(w * 0.14)
            top = base_y - int((base_y - h * 0.16) * bars[idx])
            if bx0 <= x < bx1 and top <= y <= base_y:
                r, g, b = cols[idx]
            if y == base_y and int(w * 0.05) <= x <= int(w * 0.95):
                r, g, b = 60, 60, 60
            row += bytes((r, g, b))
        rows.append(bytes(row))
    raw = b''.join(rows)
    png = b'\x89PNG\r\n\x1a\n' + png_chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + png_chunk(b'IDAT', zlib.compress(raw, 6)) + png_chunk(b'IEND', b'')
    path.write_bytes(png)

def main():
    (HERE / 'assets').mkdir(parents=True, exist_ok=True)
    (HERE / 'reference').mkdir(parents=True, exist_ok=True)
    make_figure(HERE / 'assets' / 'figure.png')
    brief = {
        'project_title': 'Multi-Omics Target and Clinical Evidence Review',
        'tools': ['ImageJ', 'PyMOL', 'IGV', 'LibreOffice Calc', 'LibreOffice Writer', 'LibreOffice Impress'],
        'results': {
            'top_target': 'PCSK9',
            'top_composite': 1.0,
            'n_eligible_targets': 15,
            'median_os_treatment_days': 210,
            'median_os_control_days': 145,
            'logrank_p': 0.0293,
            'response_rate_treatment': 0.5333,
            'response_rate_control': 0.2,
            'admet_top_target': 'HMGCR',
            'admet_top_drug': 'D002',
            'admet_top_score': 9.0467,
        },
        'figure': 'figure.png',
        'required_slides': 4,
    }
    (HERE / 'assets' / 'study_brief.json').write_text(json.dumps(brief, indent=2) + '\n')
    exp = {
        'min_slides': 4,
        'numbers': [210, 145, 0.0293, 0.5333, 0.2, 1.0],
        'keywords': ['PCSK9', 'HMGCR', 'D002'],
    }
    (HERE / 'reference' / 'expected.json').write_text(json.dumps(exp, indent=2) + '\n')
    print('assets ready')

if __name__ == '__main__':
    main()