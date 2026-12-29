#!/usr/bin/env bash
# Set up and check a Linux machine for the screen-capture skill.
#
#   ./install.sh --check        report only, change nothing
#   ./install.sh                set up what is missing, asking before each step
#   ./install.sh -y             same, without asking
#   ./install.sh --apt          also install the suggested apt packages (sudo)
#   ./install.sh --to DIR       copy the skill to DIR first (old copy -> DIR.bak-<time>)
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXT_UUID="window-calls@domandoman.xyz"
CHECK=0 YES=0 APT=0 TO=""

usage() { sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; }
while (($#)); do
  case "$1" in
    --check|-n) CHECK=1 ;;
    -y|--yes)   YES=1 ;;
    --apt)      APT=1 ;;
    --to)       TO="${2:?--to needs a folder}"; shift ;;
    -h|--help)  usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage; exit 2 ;;
  esac
  shift
done

ok()   { printf '  \033[32mok\033[0m    %s\n' "$*"; }
warn() { printf '  \033[33mmissing\033[0m %s\n' "$*"; MISSING=$((MISSING + 1)); }
info() { printf '  %s\n' "$*"; }
ask()  { ((YES)) && return 0; [[ -t 0 ]] || return 1; read -r -p "  $* [y/N] " a; [[ $a == [yY]* ]]; }
MISSING=0
APT_PKGS=()

if [[ "$(uname -s)" != Linux ]]; then
  echo "This installer is for Linux. On Windows run install.ps1." >&2; exit 2
fi

# ---------------------------------------------------------------- copy
if [[ -n "$TO" ]]; then
  TO="$(realpath -m "$TO")"
  echo "==> Copy skill to $TO"
  if [[ "$TO" == "$HERE" ]]; then
    ok "already there"
  elif ((CHECK)); then
    info "would copy $HERE -> $TO"
  else
    if [[ -e "$TO" ]]; then
      bak="$TO.bak-$(date +%Y%m%d-%H%M%S)"; mv "$TO" "$bak"; info "old copy moved to $bak"
    fi
    mkdir -p "$(dirname "$TO")" && cp -r "$HERE" "$TO" && find "$TO" -name __pycache__ -prune -exec rm -rf {} +
    ok "copied"; HERE="$TO"
  fi
fi

# ---------------------------------------------------------------- python
echo "==> Python"
if command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))'; then
  ok "$(python3 --version)"
else
  warn "python3 3.8+ (sudo apt install python3)"; APT_PKGS+=(python3)
fi
if python3 -c 'import PIL' 2>/dev/null; then ok "Pillow (fast crops)"
else info "optional: Pillow makes crops faster (sudo apt install python3-pil)"; APT_PKGS+=(python3-pil); fi

# ---------------------------------------------------------------- session
SESSION="${XDG_SESSION_TYPE:-}"
[[ -z "$SESSION" && -n "${WAYLAND_DISPLAY:-}" ]] && SESSION=wayland
[[ -z "$SESSION" && -n "${DISPLAY:-}" ]] && SESSION=x11
DESKTOP="${XDG_CURRENT_DESKTOP:-unknown}"
echo "==> Session: ${SESSION:-unknown}, desktop: $DESKTOP"

if [[ "$SESSION" == x11 ]]; then
  for t in wmctrl:wmctrl xdotool:xdotool xprop:x11-utils; do
    bin=${t%%:*} pkg=${t#*:}
    if command -v "$bin" >/dev/null; then ok "$bin"; else warn "$bin (sudo apt install $pkg)"; APT_PKGS+=("$pkg"); fi
  done
else
  if python3 -c 'import gi; gi.require_version("Gio", "2.0"); from gi.repository import Gio' 2>/dev/null; then
    ok "python3-gi"
  else
    warn "python3-gi (sudo apt install python3-gi)"; APT_PKGS+=(python3-gi)
  fi
  if [[ "$DESKTOP" == *GNOME* ]]; then
    state="$(gnome-extensions info "$EXT_UUID" 2>/dev/null | sed -n 's/^ *State: *//p')"
    enabled="$(gnome-extensions info "$EXT_UUID" 2>/dev/null | sed -n 's/^ *Enabled: *//p')"
    if [[ "$state" == ACTIVE ]]; then
      ok "GNOME extension Window Calls"
    elif [[ -n "$state" ]]; then
      warn "Window Calls is installed but $state (enabled: $enabled)"
      if ((!CHECK)) && ask "Enable Window Calls now?"; then
        gnome-extensions enable "$EXT_UUID" && ok "enabled (if it stays INACTIVE, log out and back in once)"
      fi
    else
      warn "GNOME extension Window Calls (needed to list and focus windows on Wayland)"
      info "it lets programs in your session list, move and close windows"
      if ((!CHECK)) && ask "Install Window Calls from extensions.gnome.org now? GNOME will show an Install dialog."; then
        info "click Install in the GNOME dialog ..."
        if gdbus call --session --dest org.gnome.Shell.Extensions --object-path /org/gnome/Shell/Extensions \
             --method org.gnome.Shell.Extensions.InstallRemoteExtension "$EXT_UUID" >/dev/null 2>&1 \
           || gnome-extensions info "$EXT_UUID" >/dev/null 2>&1; then
          gnome-extensions enable "$EXT_UUID" 2>/dev/null
          ok "Window Calls: $(gnome-extensions info "$EXT_UUID" 2>/dev/null | sed -n 's/^ *State: *//p')"
        else
          info "not installed (dialog cancelled?). Install it from https://extensions.gnome.org/extension/4724/window-calls/"
        fi
      fi
    fi
  else
    info "not GNOME: window focus works on GNOME (Window Calls) and X11 (wmctrl) only; screenshots use the portal"
  fi
fi

# ---------------------------------------------------------------- apt
if ((${#APT_PKGS[@]})); then
  echo "==> Packages: ${APT_PKGS[*]}"
  if ((APT && !CHECK)) && command -v apt-get >/dev/null; then
    sudo apt-get install -y "${APT_PKGS[@]}"
  else
    info "install with: sudo apt install ${APT_PKGS[*]}   (or run ./install.sh --apt)"
  fi
fi

# ---------------------------------------------------------------- self test
echo "==> Self test"
SC="$HERE/scripts"
if out="$(python3 "$SC/capture.py" --monitors 2>&1)"; then
  ok "monitors: $(python3 -c 'import json,sys; print(", ".join("{name} {width}x{height}".format(**m) for m in json.load(sys.stdin)["monitors"]) or "unknown")' <<<"$out")"
else
  warn "capture.py --monitors: $out"
fi
if out="$(python3 "$SC/open_app.py" --list 2>&1)"; then
  ok "windows visible: $(python3 -c 'import json,sys; print(len(json.load(sys.stdin)["windows"]))' <<<"$out")"
else
  warn "open_app.py --list: $out"
fi
find "$HERE" -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null

echo
if ((MISSING)); then echo "Done, $MISSING item(s) missing (see above)."; exit 1; fi
echo "Ready. Try: python3 $SC/shot.py --app <app>"
