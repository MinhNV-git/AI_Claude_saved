"""screencap: the library behind the screen-capture skill.

Three layers, each with one module per operating system where needed:

    window_*   find, open (launch), focus, minimise and measure app windows
    capture_*  grab the whole desktop (every monitor) into one PNG
    image_*    crop, zoom and draw coordinate grids on any PNG (pure Python
               or Pillow, the same on every OS)

The command-line scripts next to this package (shot.py, open_app.py,
capture.py, image_tool.py) are thin wrappers around it.
"""

import platform


class ScreencapError(RuntimeError):
    """Base class: every error the scripts report to the user."""


class CaptureError(ScreencapError):
    pass


class WindowError(ScreencapError):
    pass


class NotFound(WindowError):
    """No window matched the request."""


class ImageError(ScreencapError):
    pass


def system():
    """'Linux' or 'Windows'; raises for anything else."""
    name = platform.system()
    if name not in ("Linux", "Windows"):
        raise ScreencapError(f"{name} is not supported yet (supported: Linux, Windows)")
    return name
