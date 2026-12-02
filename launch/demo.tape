# Records docs/assets/demo.gif, the README GIF, with VHS (https://github.com/charmbracelet/vhs):
#   brew install vhs && vhs launch/demo.tape
# Run it from an empty folder with `openleads` on PATH and a throwaway OPENLEADS_HOME
# holding a few companies (Astral, Vercel, Cloudflare, JetBrains...), so signals news
# has something to find. The live search is hidden while it runs (about a minute);
# everything shown is the command's real output.
Output docs/assets/demo.gif
Set Shell "bash"
Set FontSize 17
Set Width 1360
Set Height 760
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
Type "openleads find 'dentists in Austin' -n 6"
Sleep 500ms
Enter
Sleep 3s
Hide
Wait+Screen@240s /wrote 6 leads/
Show
Sleep 6s

Hide
Type "clear"
Enter
Show
Sleep 400ms
Type "openleads signals news"
Sleep 400ms
Enter
Wait+Screen@60s /in the last two weeks/
Sleep 6s

Hide
Type "clear"
Enter
Show
Sleep 400ms
Type 'openleads "email 5 fintech founders about our tool"'
Sleep 400ms
Enter
Wait+Screen@30s /Run it/
Sleep 2.5s
Type "n"
Sleep 300ms
Enter
Sleep 3s
