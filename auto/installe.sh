#!/bin/zsh
# installe.sh           installe les rendez-vous sur ce Mac
# installe.sh retire    les enlève
DEPOT="$(cd "$(dirname "$0")/.." && pwd)"; AGENTS="$HOME/Library/LaunchAgents"; U="gui/$(id -u)"
heure() { echo "<dict><key>Hour</key><integer>$1</integer><key>Minute</key><integer>$2</integer></dict>"; }
pose() {
  local f="$AGENTS/clippeur.$1.plist"
  cat > "$f" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>clippeur.$1</string>
  <key>ProgramArguments</key><array><string>/bin/zsh</string><string>$DEPOT/auto/lance.sh</string><string>$1</string></array>
  <key>WorkingDirectory</key><string>$DEPOT</string>
  <key>StartCalendarInterval</key>$2
</dict></plist>
EOF
  launchctl bootstrap "$U" "$f" && echo "installé : $1"
}
mkdir -p "$AGENTS"
for r in gerant fabrique publication; do launchctl bootout "$U/clippeur.$r" 2>/dev/null; done
if [ "$1" = retire ]; then rm -f "$AGENTS"/clippeur.{gerant,fabrique,publication}.plist; echo "retiré"; exit 0; fi
pose gerant      "$(heure 8 20)"
pose fabrique    "<array>$(heure 9 30)$(heure 15 30)$(heure 21 0)</array>"
pose publication "<dict><key>Minute</key><integer>7</integer></dict>"
