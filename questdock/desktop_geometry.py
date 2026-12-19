"""Desktop docking geometry in the caller's Tk coordinate space."""
import ctypes
from ctypes import wintypes
from functools import lru_cache
import os


def _area(area):
    left, top, right, bottom = (int(v) for v in area)
    if right <= left or bottom <= top:
        raise ValueError('work area must have positive width and height')
    return left, top, right, bottom


def clamp_position(x, y, width, height, area):
    """Keep a rectangle inside area; pin oversized rectangles to its origin."""
    left, top, right, bottom = _area(area)
    width, height = max(1, int(width)), max(1, int(height))
    return (
        max(left, min(int(round(x)), max(left, right - width))),
        max(top, min(int(round(y)), max(top, bottom - height))),
    )


def nearest_edge(x, y, size, area, threshold=36):
    """Return the nearest edge within threshold, using the ball's outer bounds.

    Ties favor a vertical edge so releasing near a corner produces a stable
    left/right dock. Coordinates may be slightly outside the work area.
    """
    left, top, right, bottom = _area(area)
    size = max(1, int(size))
    distances = (
        ('left', abs(x - left)),
        ('right', abs(x + size - right)),
        ('top', abs(y - top)),
        ('bottom', abs(y + size - bottom)),
    )
    side, distance = min(distances, key=lambda pair: pair[1])
    return side if distance <= max(0, threshold) else None


def dock_position(side, x, y, size, area, hidden=False, peek=12):
    """Dock a square to an edge, optionally leaving only `peek` pixels visible.

    The orthogonal coordinate stays clamped. Reveal from hiding by calling this
    again with hidden=False; hidden coordinates are never persisted as anchors.
    """
    left, top, right, bottom = _area(area)
    size = max(1, int(size))
    peek = max(1, min(size, int(peek)))
    x, y = clamp_position(x, y, size, size, area)
    offset = size - peek if hidden else 0
    if side == 'left':
        x = left - offset
    elif side == 'right':
        x = right - size + offset
    elif side == 'top':
        y = top - offset
    elif side == 'bottom':
        y = bottom - size + offset
    else:
        raise ValueError('side must be left, right, top, or bottom')
    return x, y


class _MonitorInfo(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT),
                ('rcWork', wintypes.RECT), ('dwFlags', wintypes.DWORD)]


@lru_cache(maxsize=1)
def _monitor_api():
    """Cache only the API bindings. Monitor handles and work areas may change."""
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user32.MonitorFromPoint.restype = wintypes.HANDLE
    user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MonitorInfo)]
    user32.GetMonitorInfoW.restype = wintypes.BOOL
    return user32


def _windows_work_area(hwnd, point=None):
    api = _monitor_api()
    nearest = 2  # MONITOR_DEFAULTTONEAREST also recovers saved positions on removed monitors.
    if point is None:
        monitor = api.MonitorFromWindow(hwnd, nearest)
    else:
        x, y = point
        monitor = api.MonitorFromPoint(wintypes.POINT(int(x), int(y)), nearest)
    info = _MonitorInfo()
    info.cbSize = ctypes.sizeof(info)
    if not monitor or not api.GetMonitorInfoW(monitor, ctypes.byref(info)):
        raise OSError(ctypes.get_last_error(), 'monitor lookup failed')
    rect = info.rcWork
    return _area((rect.left, rect.top, rect.right, rect.bottom))


def work_area(root, point=None):
    """Return work bounds nearest a screen point, or the root window by default.

    The window and the point use the calling thread's coordinate space.
    Never change its DPI awareness. Fall back to the primary Tk screen when
    the Windows APIs are unavailable.
    """
    if os.name == 'nt':
        try:
            if point is not None:
                return _windows_work_area(None, point)
            return _windows_work_area(root.winfo_id())
        except (AttributeError, OSError, ValueError, RuntimeError):
            pass
    return (0, 0, max(1, root.winfo_screenwidth()), max(1, root.winfo_screenheight()))


def move_window(window, origin, event):
    """Drag a borderless window in desktop coordinates, including left/upper screens."""
    sx, sy, start_x, start_y = origin
    pointer = event.x_root, event.y_root
    area = work_area(window, pointer)
    x, y = clamp_position(start_x + pointer[0] - sx, start_y + pointer[1] - sy,
                          window.winfo_width(), window.winfo_height(), area)
    if (x, y) != (window.winfo_x(), window.winfo_y()):
        window.geometry(f'+{x}+{y}')
    return x, y


def child_geometry(owner, width, height, dx, dy, minimum):
    """Size and place an editor or settings page on its owner's work area."""
    area = work_area(owner)
    width = max(minimum[0], min(width, area[2] - area[0] - 12))
    height = max(minimum[1], min(height, area[3] - area[1] - 12))
    x, y = clamp_position(owner.winfo_x() + dx, owner.winfo_y() + dy, width, height, area)
    return f'{width}x{height}+{x}+{y}'


def recover_window(window):
    """Bring an off-screen dialog back after a display is unplugged."""
    area = work_area(window)
    x, y = window.winfo_x(), window.winfo_y()
    width, height = window.winfo_width(), window.winfo_height()
    if area[0] <= x and area[1] <= y and x + width <= area[2] and y + height <= area[3]:
        return
    width = min(width, area[2] - area[0])
    height = min(height, area[3] - area[1])
    x, y = clamp_position(x, y, width, height, area)
    window.geometry(f'{width}x{height}+{x}+{y}')
