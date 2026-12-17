#!/usr/bin/env python3
import xml.etree.ElementTree as ET
from pathlib import Path
paths = [
    '/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml',
    '/home/cua/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml',
    '/root/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml',
]
for fn in paths:
    p = Path(fn)
    if not p.exists():
        continue
    tree = ET.parse(p)
    root = tree.getroot()
    for parent in root.iter():
        for child in list(parent):
            val = child.attrib.get('value', '')
            if child.tag == 'property' and any(k in val for k in ('xfce4-appfinder', 'TerminalEmulator', 'xfce4-terminal', 'xfce4-run')):
                parent.remove(child)
    tree.write(p, encoding='UTF-8', xml_declaration=True)
print('stripped shortcuts')
