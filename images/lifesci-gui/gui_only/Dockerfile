FROM localhost:5000/lifesci-gui:1.5

USER root
COPY strip_shortcuts.py /tmp/strip_shortcuts.py
RUN mkdir -p /opt/gui_disabled \
 && for b in xfce4-terminal xterm uxterm gnome-terminal konsole lxterminal mate-terminal qterminal terminator tilix kitty alacritty sakura roxterm lilyterm urxvt rxvt st; do \
      for d in /usr/bin /usr/local/bin /bin /usr/sbin /usr/local/sbin; do \
        if [ -e "$d/$b" ]; then mv "$d/$b" /opt/gui_disabled/; fi; \
      done; \
    done \
 && find /usr/share/applications /etc/xdg /root/.config /home/cua/.config -maxdepth 5 -type f \( -iname '*terminal*' -o -iname 'xfce4-run.desktop' -o -iname 'xfce4-appfinder.desktop' -o -iname '*xterm*' \) -exec sh -c 'mv "$1" /opt/gui_disabled/ 2>/dev/null || true' _ {} \; 2>/dev/null || true \
 && python3 /tmp/strip_shortcuts.py \
 && printf '%s\n' '[Desktop Entry]' 'Version=1.0' 'Type=Application' 'Name=QuPath' 'Comment=Digital pathology image analysis' 'Exec=/opt/qupath/bin/QuPath %f' 'Icon=imagej1' 'Terminal=false' 'Categories=Science;Biology;Education;' > /usr/share/applications/qupath.desktop \
 && if [ -f /home/cua/.config/xfce4/panel/launcher-17/17974313851.desktop ]; then printf '%s\n' '[Desktop Entry]' 'Version=1.0' 'Type=Application' 'Name=QuPath' 'Comment=Digital pathology image analysis' 'Exec=/opt/qupath/bin/QuPath %f' 'Icon=imagej1' 'StartupNotify=true' 'Terminal=false' 'Categories=Science;Biology;Education;' 'OnlyShowIn=XFCE;' 'X-XFCE-Source=file:///usr/share/applications/qupath.desktop' > /home/cua/.config/xfce4/panel/launcher-17/17974313851.desktop; fi \
 && sed -i 's/^TerminalEmulator=.*/TerminalEmulator=false/' /home/cua/.config/xfce4/helpers.rc /etc/xdg/xfce4/helpers.rc 2>/dev/null || true \
 && rm -f /tmp/strip_shortcuts.py \
 && (which xfce4-terminal || true)
