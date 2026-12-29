#!/usr/bin/env python3
"""Bring an app's window to the front, starting the app if it is not open. No capture.

    open_app.py --app code                  # focus VS Code, or start it
    open_app.py --title "Zalo"              # a window whose title contains "Zalo"
    open_app.py --app calculator            # starts GNOME Calculator if it is not open
    open_app.py --app myapp --cmd "/opt/myapp/run.sh"   # say how to start it
    open_app.py --list                      # every window: id, title, app, frame
    open_app.py --list --app chrome         # only Chrome's windows

Prints JSON: the window, its frame {x, y, width, height} in desktop coordinates,
and "state": focused, restored-from-minimized or launched.
Exit 0 done, 2 error, 3 no window matched (with --no-launch, or the app never
showed a window).

A browser tab: its window title is the title of the tab that is active in that
window, so --title "tab title" finds the window whose active tab that is.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screencap import window  # noqa: E402
from screencap.cli import emit, non_negative_float, parser, positive_float, run  # noqa: E402


def main():
    ap = parser(__doc__)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--app", help="app name or id: code, vscode, google-chrome, chrome.exe, calculator ...")
    g.add_argument("--title", help="text in the window title (case-insensitive unless --exact)")
    ap.add_argument("--list", action="store_true", help="list windows (filtered by --app/--title if given)")
    ap.add_argument("--exact", action="store_true", help="--title must equal the whole title")
    ap.add_argument("--cmd", help="command that starts the app, when its name is not enough")
    ap.add_argument("--no-launch", action="store_true", help="only focus an open window, never start the app")
    ap.add_argument("--timeout", type=positive_float, default=20, help="seconds to wait for a launched app (20)")
    ap.add_argument("--settle", type=non_negative_float, default=0.3, help="seconds to wait after focusing (0.3)")
    args = ap.parse_args()

    if args.list:
        wins = window.backend().list_windows()
        if args.app or args.title:
            wins = window.match(wins, title=args.title, exact=args.exact, app=args.app)
        emit({"windows": wins})
        return 0
    if not (args.app or args.title):
        ap.error("give --app or --title (or --list)")
    info = window.open_window(app=args.app, title=args.title, exact=args.exact, launch=not args.no_launch,
                              command=args.cmd, timeout=args.timeout, settle=args.settle)
    emit(window.public(info))
    return 0


if __name__ == "__main__":
    run(main, "open_app")
