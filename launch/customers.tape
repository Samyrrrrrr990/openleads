# Records docs/assets/customers.gif, the first GIF in the README, with VHS
# (https://github.com/charmbracelet/vhs):  brew install vhs && vhs launch/customers.tape
# Run it from an empty folder with `openleads` on PATH and a throwaway OPENLEADS_HOME.
# Everything shown is the command's real output; the wait on live sources is hidden.
Output docs/assets/customers.gif
Set Shell "bash"
Set FontSize 17
Set Width 1360
Set Height 1000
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
Type "openleads customers mindbodyonline.com --in Austin -n 6"
Sleep 500ms
Enter
Wait+Screen@60s /Find them/
Sleep 5s
Type "y"
Sleep 300ms
Enter
Wait+Screen@60s /◆ gyms in Austin/
Sleep 1s
Hide
Wait+Screen@240s /Saved to the list/
Show
Sleep 7s
