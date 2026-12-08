import ctypes
import time

# Windows SendInput Konstanten
INPUT_MOUSE = 0

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _INPUTunion(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_ulong),
        ("union", _INPUTunion),
    ]


class WindowsMouse:
    def __init__(self):
        self._user32 = ctypes.windll.user32
        self._user32.SendInput.argtypes = (
            ctypes.c_uint,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        )
        self._user32.SendInput.restype = ctypes.c_uint

    def _send_mouse_event(self, flags: int, dx: int = 0, dy: int = 0) -> None:
        inp = INPUT(
            type=INPUT_MOUSE,
            union=_INPUTunion(
                mi=MOUSEINPUT(
                    dx=dx,
                    dy=dy,
                    mouseData=0,
                    dwFlags=flags,
                    time=0,
                    dwExtraInfo=0,
                )
            ),
        )
        sent = self._user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        if sent != 1:
            raise OSError(f"SendInput fehlgeschlagen (gesendet: {sent})")

    def _send_click(self, down_flag: int, up_flag: int) -> None:
        self._send_mouse_event(down_flag)
        time.sleep(0.1)
        self._send_mouse_event(up_flag)
        time.sleep(0.1)

    def move_mouse(self, delta_x, delta_y) -> None:
        dx = int(delta_x)
        dy = int(delta_y)

        x = max(-100, min(dx, 100))
        y = max(-100, min(dy, 100))

        self._send_mouse_event(MOUSEEVENTF_MOVE, dx=x, dy=y)

    def click_left(self) -> None:
        self._send_click(MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)

    def click_right(self) -> None:
        self._send_click(MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP)
