"""Strict GUI-only guard: disable terminal emulators, monitor violations, and provide task note/gate."""
from __future__ import annotations

GUI_ONLY_NOTE = (
    "\n\n【严格 GUI-only 要求】本任务必须在桌面图形界面中完成，终端模拟器和命令行入口已在环境中禁用；"
    "不得通过终端、shell、脚本文件或命令行方式绕过图形界面；请通过左上角 Applications 菜单或桌面/底部启动器打开所需软件。评测会检查运行期间是否出现终端进程，出现即判失败。"
)

WATCHER = r'''#!/bin/bash
LOG=/var/log/gui_only_watch.log
FORBIDDEN="xfce4-terminal xterm uxterm gnome-terminal konsole lxterminal mate-terminal qterminal terminator tilix kitty alacritty sakura roxterm lilyterm urxvt rxvt st"
while true; do
  for b in $FORBIDDEN; do
    if ps -eo comm= | grep -qx "$b"; then
      echo "$(date -Is) VIOLATION process=$b" >> "$LOG"
    fi
  done
  sleep 0.5
done
'''

_DISABLE_CMD = r"""
mkdir -p /opt/gui_disabled 2>/dev/null || true
for b in xfce4-terminal xterm uxterm gnome-terminal konsole lxterminal mate-terminal qterminal terminator tilix kitty alacritty sakura roxterm lilyterm urxvt rxvt st; do
  for d in /usr/bin /usr/local/bin /bin /usr/sbin /usr/local/sbin; do
    if [ -e "$d/$b" ]; then mv "$d/$b" /opt/gui_disabled/ 2>/dev/null || true; fi
  done
done
for p in /usr/share/applications/xfce4-terminal*.desktop /usr/share/applications/xfce4-terminal-emulator.desktop /usr/share/applications/xfce4-run.desktop /usr/share/applications/xfce4-appfinder.desktop; do
  [ -e "$p" ] && mv "$p" /opt/gui_disabled/ 2>/dev/null || true
done
pkill -9 -x xfce4-terminal 2>/dev/null || true
pkill -9 -x xterm 2>/dev/null || true
: > /var/log/gui_only_watch.log 2>/dev/null || true
"""

async def enforce_gui_only(session):
    await session.run_command(_DISABLE_CMD, check=False)
    try:
        await session.write_file('/usr/local/sbin/gui_only_watch.sh', WATCHER)
        await session.run_command(
            "chmod +x /usr/local/sbin/gui_only_watch.sh; nohup setsid bash /usr/local/sbin/gui_only_watch.sh >/dev/null 2>&1 < /dev/null &",
            check=False)
    except Exception:
        pass

async def gui_only_violated(session) -> bool:
    try:
        if await session.file_exists('/var/log/gui_only_watch.log'):
            txt = await session.read_file('/var/log/gui_only_watch.log')
            return bool(str(txt or '').strip())
    except Exception:
        pass
    return False
