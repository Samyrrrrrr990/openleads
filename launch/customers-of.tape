# Records docs/assets/customers-of.gif with VHS (https://github.com/charmbracelet/vhs):
#   brew install vhs && vhs launch/customers-of.tape
# Run it from an empty folder with `openleads` on PATH and a throwaway OPENLEADS_HOME.
# Everything shown is the command's real output, read live from linear.app.
Output docs/assets/customers-of.gif
Set Shell "bash"
Set FontSize 17
Set Width 1360
Set Height 900
Set Padding 28
Set LineHeight 1.25
Set TypingSpeed 38ms
Set Theme { "name": "OpenLeads", "black": "#1c1c1c", "red": "#f87171", "green": "#4ade80", "yellow": "#facc15", "blue": "#5b8cff", "magenta": "#c084fc", "cyan": "#67e8f9", "white": "#e5e5e5", "brightBlack": "#737373", "brightRed": "#fca5a5", "brightGreen": "#86efac", "brightYellow": "#fde047", "brightBlue": "#93b4ff", "brightMagenta": "#d8b4fe", "brightCyan": "#a5f3fc", "brightWhite": "#ffffff", "background": "#0b0b0c", "foreground": "#e5e5e5", "selection": "#346bf1", "cursor": "#5b8cff" }

Hide
Type "export PS1='\[\e[38;5;69m\]\$\[\e[0m\] ' && clear"
Enter
Sleep 1s
Show

Sleep 600ms
Type "openleads customers-of linear.app -n 16"
Sleep 500ms
Enter
Wait+Screen@90s /with a website/
Sleep 7s
