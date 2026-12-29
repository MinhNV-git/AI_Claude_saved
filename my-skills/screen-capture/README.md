# screen-capture skill

Bring an app's window (or a browser tab) to the front, take a screenshot, keep only the part that is needed,
and give the focus back to the window you were using. It can also just open an app's window on request.
Works on Linux (Debian/Ubuntu, GNOME Wayland or X11) and Windows. Pure Python 3.8+, no package is required on Windows;
Pillow is used when present (crops are ~30x faster).

## Install

The skill is normally installed with the rest of this repo (`./install.sh` at the repo root copies it to
`~/.claude/skills/screen-capture`). Then set up the machine with the skill's own installer.

### Linux

```bash
cd ~/.claude/skills/screen-capture     # or this folder in the repo
./install.sh --check                   # report only, changes nothing
./install.sh                           # set up what is missing (asks before each step)
./install.sh --apt                     # also install the apt packages it suggests (uses sudo)
```

What it checks and sets up:

| Item | Needed for | How |
|---|---|---|
| Python 3.8+ | everything | `sudo apt install python3` |
| `python3-gi` | screenshots and windows on GNOME Wayland | `sudo apt install python3-gi` (preinstalled on GNOME) |
| GNOME extension **Window Calls** (`window-calls@domandoman.xyz`) | listing / focusing windows on GNOME Wayland | GNOME shows an **Install** dialog; click it. No log-out needed. |
| `wmctrl`, `xdotool`, `xprop` | listing / focusing / minimising windows on X11 | `sudo apt install wmctrl xdotool x11-utils` |
| Pillow (optional) | faster crops | `sudo apt install python3-pil` |

The first screenshot on GNOME may show a dialog asking to allow screenshots: click **Allow** (asked once).

Window Calls lets any program in your session list, move or close windows. Remove it with
`gnome-extensions uninstall window-calls@domandoman.xyz`.

### Windows

```powershell
cd $env:USERPROFILE\.claude\skills\screen-capture
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Check   # report only
powershell -ExecutionPolicy Bypass -File .\install.ps1          # set up what is missing
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Pillow  # also pip install pillow (optional)
```

It checks for Python 3.8+ (`py` or `python`; install from python.org or `winget install Python.Python.3.12`) and runs a self test.
Windows needs nothing else: windows are found and focused through Win32, screenshots use Pillow or PowerShell.
The Windows code has not been tested on a real Windows machine yet.

### Copy to another folder

Both installers take a target: `./install.sh --to ~/.claude/skills/screen-capture` / `.\install.ps1 -To <dir>`.
An existing copy is moved to `<dir>.bak-<time>` first.

## Use

`$SC` = the `scripts` folder. Use `python3` on Linux, `python` or `py` on Windows.

```bash
# capture
python3 $SC/shot.py --app code                         # whole VS Code window -> <Pictures>/screen-capture/code-<time>.png
python3 $SC/shot.py --title "Zalo" --dir ~/shots --name zalo   # -> ~/shots/zalo.png
python3 $SC/shot.py --app google-chrome --box 0,0,1920,90      # part of the window: x,y,w,h inside it
python3 $SC/shot.py --screen --monitor primary         # a whole monitor
python3 $SC/shot.py --app code --out /tmp/vscode.png   # exact file

# open an app (focus it, or start it) without capturing
python3 $SC/open_app.py --app code
python3 $SC/open_app.py --list                         # every window: id, title, app, frame

# cut a smaller part out of a saved image
python3 $SC/image_tool.py grid shot.png --out /tmp/grid.png    # labelled coordinates to read a box
python3 $SC/image_tool.py crop shot.png --box 40,60,800,500 --replace
```

What `shot.py` does:

1. Finds the window (`--app` app id / exe name, `--title` text in the title). If none is open, it starts the app
   (`.desktop` entry on Linux, Start menu shortcut / PATH / App Paths on Windows; `--cmd` to say how; `--no-launch` to forbid).
2. Brings it to the front (un-minimising it), waits `--settle` seconds (0.5) for it to redraw.
3. Captures every monitor into a temporary file.
4. Gives the focus back to the window that had it, and minimises the target again if it was minimised (`--no-restore` to skip).
5. Crops the window, or `--box` inside it (`--pad`, `--scale` optional), saves the crop, deletes the temporary file.

Default folder: `$SCREEN_CAPTURE_DIR`, else `<Pictures>/screen-capture`. File name: `--name`, else `<app>-<YYYYmmdd-HHMMSS-mmm>`.

Browser tabs: a browser window's title is the title of its active tab, so `--title "<tab title>"` finds it. A tab that is not
the active one in its window has to be switched to first (for example with Claude in Chrome); the scripts do not switch tabs.

## Layout

```
SKILL.md            instructions for Claude
README.md           this file
install.sh          Linux setup and check
install.ps1         Windows setup and check
scripts/
  shot.py           focus -> capture -> restore -> crop (main command)
  open_app.py       focus or launch an app, list windows
  image_tool.py     grid / crop / info on any PNG
  capture.py        full desktop screenshot that is kept (low level)
  screencap/        the library
    window.py         find / open / restore windows (shared)
    window_linux.py   GNOME Window Calls over D-Bus, X11 wmctrl; .desktop launching
    window_windows.py Win32 via ctypes; Start menu launching
    capture.py        lock, monitor layout, coordinates (shared)
    capture_linux.py  xdg-desktop-portal, gnome-screenshot, grim, spectacle; X11 tools
    capture_windows.py Pillow ImageGrab, PowerShell System.Drawing
    image.py          crop / grid / clamp to frame (shared)
    image_engine.py   Pillow, or a pure-Python PNG reader/writer
    paths.py          default folder, unique names, temp files
    cli.py            argument types, JSON output, exit codes
```

To support another OS, add `window_<os>.py` and `capture_<os>.py` with the same functions and register them in
`window.py` / `capture.py` (`backend()`).

## Exit codes

`0` done · `2` error (message on stderr) · `3` no window matched.
