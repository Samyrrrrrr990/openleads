# Records docs/assets/lookup.gif and lookup.mp4 with VHS (https://github.com/charmbracelet/vhs):
#   mkdir -p docs/assets && cp launch/cold.eml . && vhs launch/lookup.tape
# Run it from an empty folder with `openleads` on PATH and a throwaway OPENLEADS_HOME, after
# running `openleads log linear.app --only pricing` once so the archived copies are cached.
# Everything shown is real output; cold.eml is an invented email with GMass's real tracking host.
Output docs/assets/lookup.gif
Output docs/assets/lookup.mp4
Set Shell "bash"
Set FontSize 20
Set Width 1360
Set Height 860
Set Padding 30
Set LineHeight 1.25
Set TypingSpeed 40ms
Set Framerate 24
Set Theme { "name": "OpenLeads", "black": "#1c1c1c", "red": "#f87171", "green": "#4ade80", "yellow": "#facc15", "blue": "#5b8cff", "magenta": "#c084fc", "cyan": "#67e8f9", "white": "#e5e5e5", "brightBlack": "#737373", "brightRed": "#fca5a5", "brightGreen": "#86efac", "brightYellow": "#fde047", "brightBlue": "#93b4ff", "brightMagenta": "#d8b4fe", "brightCyan": "#a5f3fc", "brightWhite": "#ffffff", "background": "#0b0b0c", "foreground": "#e5e5e5", "selection": "#346bf1", "cursor": "#5b8cff" }

Hide
Type "export PS1='\[\e[38;5;69m\]\$\[\e[0m\] ' && clear"
Enter
Sleep 1s
Show

Sleep 500ms
Type "openleads xray stripe.com"
Sleep 400ms
Enter
Wait+Screen@30s /add --evidence/
Sleep 4500ms
Hide
Type "clear"
Enter
Sleep 300ms
Show
Type "openleads log linear.app --only pricing"
Sleep 400ms
Enter
Wait+Screen@90s /Share it/
Sleep 5s
Hide
Type "clear"
Enter
Sleep 300ms
Show
Type "openleads unmask cold.eml"
Sleep 400ms
Enter
Wait+Screen@30s /Ask where/
Sleep 6s
