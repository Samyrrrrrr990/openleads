#!/bin/bash
# Records the README GIF and the launch video. Everything on screen is the commands' real output.
# launch/cold.eml is an invented email with GMass's real tracking host.
#
#   brew install vhs ffmpeg
#   openleads log linear.app --only pricing      # once, so the archived copies are cached
#   bash launch/lookup.sh OUT_DIR [CARDS_DIR]    # needs `openleads` on PATH
#
# Writes OUT_DIR/lookup.gif, and with a folder of title cards (v0.png to v4.png), OUT_DIR/launch.mp4.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="$1"; cards="${2:-}"
mkdir -p "$out"; cp "$here/cold.eml" "$out/"; cd "$out"

tape() {  # name, command, text to wait for, seconds to hold
cat > "$1.tape" <<TAPE
Output $1.mp4
Set Shell "bash"
Set FontSize 18
Set Width 1360
Set Height 860
Set Padding 30
Set LineHeight 1.22
Set TypingSpeed 42ms
Set Framerate 24
Set Theme { "name": "OpenLeads", "black": "#1c1c1c", "red": "#f87171", "green": "#4ade80", "yellow": "#facc15", "blue": "#5b8cff", "magenta": "#c084fc", "cyan": "#67e8f9", "white": "#e5e5e5", "brightBlack": "#737373", "brightRed": "#fca5a5", "brightGreen": "#86efac", "brightYellow": "#fde047", "brightBlue": "#93b4ff", "brightMagenta": "#d8b4fe", "brightCyan": "#a5f3fc", "brightWhite": "#ffffff", "background": "#0b0b0c", "foreground": "#e5e5e5", "selection": "#346bf1", "cursor": "#5b8cff" }
Hide
Type "export PS1='\[\e[38;5;69m\]\\$\[\e[0m\] ' && clear"
Enter
Sleep 1s
Show
Sleep 400ms
Type "$2"
Sleep 400ms
Enter
Wait+Screen@30s /$3/
Sleep $4
TAPE
vhs "$1.tape" > "$1.log" 2>&1
}
tape xray "openleads xray stripe.com" "add --evidence" 5s &
tape log "openleads log linear.app --only pricing" "Share it" 5s &
tape unmask "openleads unmask cold.eml" "Ask where" 6s &
wait
printf "file '%s'\n" xray.mp4 log.mp4 unmask.mp4 > clips.txt
ffmpeg -v error -y -f concat -safe 0 -i clips.txt -vf "fps=12,scale=1200:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none" lookup.gif
if [ -n "$cards" ]; then
  still() { ffmpeg -v error -y -loop 1 -t "$2" -i "$cards/$1.png" -vf "scale=1360:860,fps=24,format=yuv420p,fade=in:0:6" -c:v libx264 "$1.mp4"; }
  still v0 2.6 & still v1 1.8 & still v2 1.8 & still v3 1.8 & still v4 4 & wait
  inputs=(); for c in v0 v1 xray v2 log v3 unmask v4; do inputs+=(-i "$c.mp4"); done
  ffmpeg -v error -y "${inputs[@]}" -filter_complex "$(for i in 0 1 2 3 4 5 6 7; do printf '[%s:v]scale=1360:860,fps=24,format=yuv420p,setsar=1[c%s];' $i $i; done)[c0][c1][c2][c3][c4][c5][c6][c7]concat=n=8:v=1[v]" -map "[v]" -c:v libx264 -crf 20 -movflags +faststart launch.mp4
fi
ls -la lookup.gif launch.mp4 2>/dev/null || true
