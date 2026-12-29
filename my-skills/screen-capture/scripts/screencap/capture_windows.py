"""Windows capture backend (not yet tested on a real Windows machine).

Methods: Pillow ImageGrab (all monitors), then a PowerShell + System.Drawing
fallback that needs nothing installed. Monitors come from the Win32 API via
ctypes. The process is made DPI aware so every number is in physical pixels.
"""

import ctypes
import os
import subprocess

from . import CaptureError

try:  # per-monitor DPI awareness, so coordinates are not scaled by Windows
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _check_file(path):
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        raise CaptureError(f"no image was written to {path}")


def _pillow(out_path):
    try:
        from PIL import ImageGrab
    except ImportError:
        raise CaptureError("Pillow is not installed (pip install pillow)")
    ImageGrab.grab(all_screens=True).save(out_path)
    _check_file(out_path)


_PS_SCRIPT = r"""
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition 'using System.Runtime.InteropServices; public class ScDpi { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }'
[ScDpi]::SetProcessDPIAware() | Out-Null
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
$bmp.Save($env:SC_OUT, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
"""


def _powershell(out_path):
    env = dict(os.environ, SC_OUT=os.path.abspath(out_path))
    p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_SCRIPT],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", env=env, timeout=60)
    if p.returncode != 0:
        raise CaptureError(f"powershell failed: {p.stderr.strip()[:300]}")
    _check_file(out_path)


METHODS = {"pillow": _pillow, "powershell": _powershell}


def capture(out_path, method=None):
    names = [method] if method else ["pillow", "powershell"]
    errors = []
    for name in names:
        if name not in METHODS:
            raise CaptureError(f"unknown method {name!r}; choose from {', '.join(METHODS)}")
        try:
            METHODS[name](out_path)
            return name
        except Exception as e:
            errors.append(f"{name}: {e}")
    raise CaptureError("every capture method failed:\n  " + "\n  ".join(errors))


def list_monitors():
    from ctypes import wintypes

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
                    ("szDevice", wintypes.WCHAR * 32)]

    user32 = ctypes.windll.user32
    out = []
    proc_type = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC,
                                   ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def callback(hmon, _hdc, _rect, _data):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcMonitor
            out.append({"name": info.szDevice, "x": r.left, "y": r.top,
                        "width": r.right - r.left, "height": r.bottom - r.top,
                        "primary": bool(info.dwFlags & 1), "scale": 1.0})
        return 1

    user32.EnumDisplayMonitors(None, None, proc_type(callback), 0)
    return sorted(out, key=lambda m: (m["x"], m["y"]))
