#!/bin/bash
# Runs inside the live system before the desktop starts.
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq 2>&1 | tail -2
apt-get install -y -qq gnome-shell-extension-arc-menu papirus-icon-theme gnome-calculator 2>&1 | tail -2
curl -sf http://10.0.2.2:8000/files.tar | tar x -C / --no-same-owner || wget -qO- http://10.0.2.2:8000/files.tar | tar x -C / --no-same-owner
dconf update
X=$(ls -d /usr/share/gnome-shell/extensions/arcmenu*); echo "ARC $X"; grep -h '"version\|shell-version' -A3 $X/metadata.json
S=$(ls $X/schemas/*.xml /usr/share/glib-2.0/schemas/*arcmenu*.xml 2>/dev/null | head -1); echo "SCHEMA $S"
[ -n "$S" ] && python3 - "$S" <<'P' || true
import re,sys
s=open(sys.argv[1]).read()
for n,b in re.findall(r'<enum id="([^"]+)">(.*?)</enum>',s,re.S): print('ENUM',n.split('.')[-1],re.findall(r'nick="([^"]+)',b))
for a,b in re.findall(r'<key ([^>]*)>(.*?)</key>',s,re.S):
    d=re.search(r'<default>(.*?)</default>',b,re.S); print('KEY',re.search(r'name="([^"]+)',a).group(1),re.search(r'(?:type|enum)="([^"]+)',a).group(1).split('.')[-1],' '.join(d.group(1).split())[:110] if d else '')
P
