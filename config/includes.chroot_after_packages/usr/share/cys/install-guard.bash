# Cys Install Guard for tools that Python's own start-up file cannot reach: npm,
# uv, and pip from conda or pyenv. It covers what is typed in a terminal. pip with
# Cys's own Python is covered everywhere, see sitecustomize.py.

_cys_guard() {
	[[ ${CYS_INSTALL_GUARD:-} == off || -e /run/cys/virus-lab-on || -e ~/.config/cys/install-guard-off ]] && return 0
	[[ -n $(type -P "$1") ]] || return 0
	/usr/libexec/cys-install-guard "${@:2}"
}

# Prints the first word that is not an option.
_cys_first_word() {
	local word
	for word; do [[ $word == -* ]] || { printf '%s' "$word"; return; }; done
}

npm() {
	case $(_cys_first_word "$@") in
		install | i | in | ins | add | ci | isntall | update | up | upgrade) _cys_guard npm --npm "$@" || return ;;
	esac
	command npm "$@"
}

# These fetch a package and run it at once, unless the project already has it.
npx() {
	local name
	name=$(_cys_first_word "$@")
	[[ -z $name || -e node_modules/.bin/${name%@*} ]] || _cys_guard npm --npm install "$name" || return
	command npx "$@"
}

# npm reads the same packages, so it does the looking for these two.
pnpm() {
	case $(_cys_first_word "$@") in install | i | add) _cys_guard npm --npm "$@" || return ;; esac
	command pnpm "$@"
}
yarn() {
	case $(_cys_first_word "$@") in add) _cys_guard npm --npm "$@" || return ;; esac
	command yarn "$@"
}

uv() {
	case $(_cys_first_word "$@") in pip | add | tool | sync) _cys_guard uv --uv "$@" || return ;; esac
	command uv "$@"
}
uvx() {
	[[ $# -eq 0 || $1 == -* ]] || _cys_guard uvx --uv tool run "$1" || return
	command uvx "$@"
}

_cys_pip() {
	local path python
	path=$(type -P "$1")
	if [[ $(_cys_first_word "${@:2}") == install && -r $path ]]; then
		IFS= read -r python < "$path"
		python=${python#\#!}
		# Cys's own Python checks by itself, also inside virtual environments.
		if [[ -x $python && $(readlink -f "$python") != /usr/bin/python3* ]]; then
			_cys_guard "$1" "$python" "${@:2}" || return
		fi
	fi
	command "$@"
}
pip() { _cys_pip pip "$@"; }
pip3() { _cys_pip pip3 "$@"; }
