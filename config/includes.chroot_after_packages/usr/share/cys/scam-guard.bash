# Cys scam guard, for interactive bash. Checks a command when Enter is pressed
# and asks first if it matches a common scam. Remove the line that loads this
# from ~/.bashrc to turn it off.

# Sets REPLY to the reason a command looks like a scam, or returns 1.
_cys_scam_reason() {
	local get='(curl|wget)[[:space:]]' run='(sudo[[:space:]]+)?(/bin/|/usr/bin/)?(ba|da|z)?sh|(sudo[[:space:]]+)?(python3?|perl)'
	local remote='anydesk|teamviewer|rustdesk|ultraviewer|supremo|screenconnect|connectwise|splashtop|aeroadmin|ammyy'
	local line=${1,,}
	if [[ $line =~ $get.*\|[[:space:]]*($run)([[:space:]]|$) || $line =~ (sh|bash|eval|source|\.)[[:space:]].*(\$|\<)\([[:space:]]*(curl|wget) ]]; then
		REPLY="It downloads a program from a website and runs it straight away."
	elif [[ $line =~ base64[[:space:]]+(-d|--decode).*\|[[:space:]]*($run)([[:space:]]|$) ]]; then
		REPLY="It runs hidden instructions that have been scrambled."
	elif [[ $line =~ (apt|apt-get|dpkg|flatpak|snap)[[:space:]].*($remote) ]]; then
		REPLY="It installs an app that lets someone else control this computer."
	else
		return 1
	fi
}

_cys_scam_guard() {
	local REPLY answer terminal
	_cys_scam_reason "$READLINE_LINE" || return 0
	printf '\n\033[1;38;5;203mStop and check this command.\033[0m\n%s\n' "$REPLY"
	printf 'If a person, pop-up or website told you to paste it, it is probably a scam.\n'
	# The terminal is in editing mode here, where Enter would not end the answer.
	terminal=$(stty -g < /dev/tty)
	stty sane < /dev/tty
	IFS= read -r -p 'Type RUN to run it anyway, or press Enter to cancel: ' answer < /dev/tty
	stty "$terminal" < /dev/tty
	if [[ $answer != RUN ]]; then
		READLINE_LINE='' READLINE_POINT=0
		printf 'Cancelled. Nothing was run.\n'
	fi
}

if [[ $- == *i* && ! -e /run/cys/virus-lab-on ]]; then
	bind -x '"\C-x\C-y": _cys_scam_guard'
	bind '"\C-x\C-a": accept-line'
	# Both ways a line can end. Text typed or pasted early arrives with the second.
	bind '"\C-m": "\C-x\C-y\C-x\C-a"'
	bind '"\C-j": "\C-x\C-y\C-x\C-a"'
	# Check packages before npm, uv and other tools install them.
	. /usr/share/cys/install-guard.bash
fi
