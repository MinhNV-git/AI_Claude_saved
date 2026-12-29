---
name: screen-capture
description: Bring an app's window or a browser tab to the front, screenshot it, keep only the part that is needed, then give the focus back. Also opens (focuses or launches) an app on request without capturing. Use when the user asks to capture, screenshot or "chụp màn hình" something, or to open/show an app window, on Linux or Windows.
---

# Screen capture

The scripts are in this skill's `scripts/` folder (normally `~/.claude/skills/screen-capture/scripts/`), called `$SC` below.
Run them with `python3` on Linux and `python` (or `py`) on Windows. Setup on a new machine: see `README.md` / `install.sh` / `install.ps1`.

| Script | Job |
|---|---|
| `shot.py` | **Main one.** Focus the window (launch the app if needed) → capture → focus the previous window again → crop → save only the crop. The full screenshot is a temp file, always deleted. |
| `open_app.py` | Bring an app's window to the front, or start the app. No capture. `--list` lists windows. |
| `image_tool.py` | `grid` (labelled coordinates), `crop`, `info` on any PNG. For cutting a smaller part out of a `shot.py` result. |
| `capture.py` | Low level: full desktop screenshot that is kept (with a `.png.json` monitor layout). Rarely needed. |

All print JSON. Exit code 0 = done, 2 = error (message on stderr), 3 = no window matched.

## Capture a window or a part of it

1. **Pick the target.** `--app` matches the app id (`code`, `vscode`, `google-chrome`, `chrome.exe`, `calculator`...),
   `--title` matches text in the window title (add `--exact` for the whole title). Not sure what is open? `python3 $SC/open_app.py --list`.
   - **Browser tab**: a browser window's title is the title of its *active* tab. If the tab is not the active one in its window,
     switch to it first (Claude in Chrome), then use `--title "<tab title>"`.
2. **Capture.**
   ```bash
   python3 $SC/shot.py --app code                                   # whole VS Code window
   python3 $SC/shot.py --title "Zalo" --dir ~/shots --name zalo     # -> ~/shots/zalo.png
   python3 $SC/shot.py --app google-chrome --box 0,0,1920,90        # part: x,y,w,h inside the window
   python3 $SC/shot.py --screen --monitor primary                   # a whole monitor, no window
   ```
   - Save location: `--out FILE`, or `--dir DIR` (+ `--name NAME`). If the user gave no folder, use the default:
     `$SCREEN_CAPTURE_DIR`, else `<Pictures>/screen-capture/<app>-<time>.png`.
   - The JSON gives `path`, `width`, `height`, `window`, `frame` (the window in desktop coordinates), `state`
     (`focused`, `restored-from-minimized`, `launched`) and `restored` (what was put back).
   - The app is launched when it is not open (`--no-launch` to forbid, `--cmd "..."` when its name is not enough).
     A launched app is left open.
   - The focus goes back to the window that had it, and a window that was minimised is minimised again.
     `--no-restore` leaves the target in front.
3. **Only a part of the window, position unknown?** Capture the whole window first, read coordinates, then crop *in place*
   so no extra image is kept:
   ```bash
   python3 $SC/shot.py --app code --out /tmp/sc-win.png
   python3 $SC/image_tool.py grid /tmp/sc-win.png --out /tmp/sc-grid.png          # open it, read x,y labels
   python3 $SC/image_tool.py grid /tmp/sc-win.png --box 300,60,800,400 --scale 2 --step 50 --out /tmp/sc-zoom.png  # exact edges
   python3 $SC/image_tool.py crop /tmp/sc-win.png --box 330,70,760,380 --out <final path>
   ```
   Then delete `/tmp/sc-*`. (Or `crop ... --replace` to overwrite the input with the crop.)
   When the box is known up front, give it to `shot.py --box` directly: same window coordinates.
4. **Check**: open the saved PNG and compare it with the request. If an edge is cut or there is too much around it,
   adjust the box (`--pad N` adds a margin) and run again. Then give the user the path.

## Open an app without capturing

```bash
python3 $SC/open_app.py --app code           # focus VS Code, or start it
python3 $SC/open_app.py --title "Zalo"
python3 $SC/open_app.py --app myapp --cmd "/opt/myapp/run.sh"
```

## When something fails

- `the GNOME extension 'Window Calls' is needed` (Linux, GNOME on Wayland): run the skill's `install.sh` (asks GNOME to install
  it; the user clicks **Install**) or ask the user to install it. Until then, ask the user to bring the window forward and use
  `shot.py --screen` with `--delay`.
- A GNOME dialog asking to allow screenshots: tell the user to click **Allow** (asked once).
- `warning` in the JSON (image almost one flat colour, often black): the capture method cannot see the screen; open the image to check.
- No window matched (exit 3): run `open_app.py --list` and pick the right `--app` / `--title`. Several matches: `other_matches` lists them.
- Windows: written for Win32 (nothing to install) but not yet tested on a real Windows machine; check the first results carefully.

## Rules

- Capture only when the user asks. A screenshot can show private messages, passwords or other people's data: crop to what was
  asked, keep only the crop, and do not send or upload images anywhere unless the user asks.
- Do not click or type in other windows while capturing unless the user asked for it.
- Tested machine: Debian 13, GNOME 48 on Wayland, two 1920x1080 monitors (eDP-1 left, DP-4 right and primary).
