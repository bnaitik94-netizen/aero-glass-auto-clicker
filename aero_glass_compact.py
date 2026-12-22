import ctypes
from ctypes import wintypes
import queue
import random
import threading
import time
import tkinter as tk
import winsound
from PIL import Image, ImageDraw, ImageFilter, ImageTk
from pynput.keyboard import Key, Listener as KeyboardListener

# 1. High-DPI Scaling Lock (Ensures 1:1 screen pixel accuracy on Windows)
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# Win32 Constants
INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

CREATE_WAITABLE_TIMER_HIGH_RESOLUTION = 0x00000002
TIMER_ALL_ACCESS = 0x001F0003
WAIT_OBJECT_0 = 0

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33


# Win32 SendInput & Kernel Timer Structures
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", _INPUT_UNION),
    ]


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_dwmapi = ctypes.WinDLL("dwmapi", use_last_error=False)

_user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
_user32.SendInput.restype = wintypes.UINT
_user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
_user32.SetCursorPos.restype = wintypes.BOOL
_user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
_user32.GetCursorPos.restype = wintypes.BOOL
_user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT
]
_user32.SetWindowPos.restype = wintypes.BOOL

_kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.SetEvent.argtypes = [wintypes.HANDLE]
_kernel32.SetEvent.restype = wintypes.BOOL
_kernel32.ResetEvent.argtypes = [wintypes.HANDLE]
_kernel32.ResetEvent.restype = wintypes.BOOL
_kernel32.CreateWaitableTimerExW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_kernel32.CreateWaitableTimerExW.restype = wintypes.HANDLE
_kernel32.CreateWaitableTimerW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateWaitableTimerW.restype = wintypes.HANDLE
_kernel32.SetWaitableTimer.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(ctypes.c_int64), wintypes.LONG, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL
]
_kernel32.SetWaitableTimer.restype = wintypes.BOOL
_kernel32.WaitForMultipleObjects.argtypes = [
    wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE), wintypes.BOOL, wintypes.DWORD
]
_kernel32.WaitForMultipleObjects.restype = wintypes.DWORD
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL


def _make_mouse_packet(flags_seq):
    """Builds a reusable Win32 INPUT array for zero-allocation click dispatch."""
    arr = (INPUT * len(flags_seq))()
    for i, flag in enumerate(flags_seq):
        arr[i].type = INPUT_MOUSE
        arr[i].u.mi.dwFlags = flag
    return arr


_CLICK_PACKETS = {
    "Left": (_make_mouse_packet((MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)), 2),
    "Right": (_make_mouse_packet((MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP)), 2),
    "Double": (
        _make_mouse_packet((MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)),
        4,
    ),
}
_INPUT_SIZE = ctypes.sizeof(INPUT)


def apply_win11_glass(hwnd):
    """Enables Windows 11 native rounded corners and dark window frame without DWM acrylic drag lag."""
    try:
        _dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(ctypes.c_int(2)), 4)
        _dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(ctypes.c_int(1)), 4)
    except Exception:
        pass


def make_clickthrough(hwnd):
    """Allows mouse clicks to pass straight through the target HUD border without stealing focus."""
    try:
        s = _user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        _user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE, s | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        )
    except Exception:
        pass


# 2. Click-Through Target Area HUD Overlay
class TargetHudOverlay:
    def __init__(self, root):
        self.root = root
        self.win = None

    def show(self, coords):
        self.hide()
        if not coords:
            return
        x1, y1, x2, y2 = coords
        w, h = max(12, x2 - x1), max(12, y2 - y1)
        self.win = tk.Toplevel(self.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", "#000001")
        self.win.config(bg="#000001")
        self.win.geometry(f"{w}x{h}+{x1}+{y1}")

        c = tk.Canvas(self.win, bg="#000001", highlightthickness=0)
        c.pack(fill="both", expand=True)
        c.create_rectangle(2, 2, w - 2, h - 2, outline="#0ea5e9", width=2, dash=(5, 4))
        b = min(14, w // 3, h // 3)
        for cx, cy, dx, dy in [(2, 2, 1, 1), (w - 2, 2, -1, 1), (2, h - 2, 1, -1), (w - 2, h - 2, -1, -1)]:
            c.create_line(cx, cy, cx + dx * b, cy, fill="#38bdf8", width=3)
            c.create_line(cx, cy, cx, cy + dy * b, fill="#38bdf8", width=3)

        self.win.update_idletasks()
        hwnd = _user32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
        make_clickthrough(hwnd)
        make_clickthrough(self.win.winfo_id())

    def hide(self):
        if self.win:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None


# 3. Virtual-Screen Drag Area Selector
class ScreenAreaSelector:
    def __init__(self, parent, callback):
        self.callback = callback
        self.vx = _user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
        self.vy = _user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        vw = _user32.GetSystemMetrics(SM_CXVIRTUALSCREEN) or parent.winfo_screenwidth()
        vh = _user32.GetSystemMetrics(SM_CYVIRTUALSCREEN) or parent.winfo_screenheight()

        self.top = tk.Toplevel(parent)
        self.top.overrideredirect(True)
        self.top.geometry(f"{vw}x{vh}+{self.vx}+{self.vy}")
        self.top.attributes("-alpha", 0.38)
        self.top.attributes("-topmost", True)
        self.top.config(cursor="cross", bg="#020617")

        self.c = tk.Canvas(self.top, cursor="cross", bg="#020617", highlightthickness=0)
        self.c.pack(fill="both", expand=True)
        pw = parent.winfo_screenwidth()
        self.c.create_text(
            (pw // 2) - self.vx,
            42 - self.vy,
            text="DRAG TO SELECT CLICK AREA  •  [ESC / RIGHT-CLICK] CANCEL",
            fill="#38bdf8",
            font=("Segoe UI", 13, "bold"),
        )
        self.sx = self.sy = 0
        self.rect = self.txt = None
        self.c.bind("<ButtonPress-1>", self.on_press)
        self.c.bind("<B1-Motion>", self.on_drag)
        self.c.bind("<ButtonRelease-1>", self.on_release)
        self.c.bind("<ButtonPress-3>", lambda e: self.finish(None))
        self.top.bind("<Escape>", lambda e: self.finish(None))
        self.top.focus_force()

    def on_press(self, e):
        self.sx, self.sy = self.top.winfo_pointerx(), self.top.winfo_pointery()
        cx, cy = self.sx - self.vx, self.sy - self.vy
        self.rect = self.c.create_rectangle(
            cx, cy, cx, cy, outline="#38bdf8", width=2, fill="#0284c7", stipple="gray25"
        )
        self.txt = self.c.create_text(
            cx, cy - 8, text="0×0", fill="#ffffff", font=("Segoe UI", 10, "bold"), anchor="sw"
        )

    def on_drag(self, e):
        if self.rect is None:
            return
        px, py = self.top.winfo_pointerx(), self.top.winfo_pointery()
        x1, y1 = self.sx - self.vx, self.sy - self.vy
        x2, y2 = px - self.vx, py - self.vy
        self.c.coords(self.rect, x1, y1, x2, y2)
        self.c.coords(self.txt, min(x1, x2), min(y1, y2) - 6)
        self.c.itemconfig(self.txt, text=f"{abs(px - self.sx)}×{abs(py - self.sy)} px")

    def on_release(self, e):
        if self.rect is None:
            return
        ex, ey = self.top.winfo_pointerx(), self.top.winfo_pointery()
        x1, y1, x2, y2 = min(self.sx, ex), min(self.sy, ey), max(self.sx, ex), max(self.sy, ey)
        if x2 - x1 < 8:
            x2 = x1 + 20
        if y2 - y1 < 8:
            y2 = y1 + 20
        self.finish((x1, y1, x2, y2))

    def finish(self, coords):
        self.top.destroy()
        self.callback(coords)


# 4. Anti-Aliased Liquid Glass Pill Generator (2x Supersampled)
def make_glass_pill(w, h, c1, c2, radius=18, border_alpha=185):
    sw, sh, sr = w * 2, h * 2, radius * 2
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    grad = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    span = max(1, sw - 1)
    for x in range(sw):
        t = x / span
        col = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)) + (255,)
        gd.line([(x, 0), (x, sh)], fill=col)

    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, sw - 1, sh - 1), radius=sr, fill=255)
    img.paste(grad, (0, 0), mask)
    ImageDraw.Draw(img).rounded_rectangle(
        (1, 1, sw - 2, sh - 2), radius=sr, outline=(195, 238, 255, border_alpha), width=2
    )
    return ImageTk.PhotoImage(img.resize((w, h), Image.Resampling.LANCZOS))


# 5. Compact iOS Liquid Glass Floating App (320 x 430)
class CompactAeroGlassClicker(tk.Tk):
    W, H = 320, 430
    MINI_H = 34
    MIN_CPS = 10
    MAX_CPS = 300
    CPS_STEP = 10
    CPS_PRESETS = (10, 20, 60, 120, 200, 300)
    SCALE_LABELS = (10, 50, 100, 150, 200, 250, 300)
    TRACK_X1 = 22
    TRACK_X2 = 298
    TRACK_Y = 297

    def __init__(self):
        super().__init__()
        self.title("Aero Glass Clicker")
        self.geometry(f"{self.W}x{self.H}+80+80")
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.96)
        self.config(bg="#040b1a")

        # State
        self.hud = TargetHudOverlay(self)
        self.is_clicking = False
        self.is_mini = False
        self.click_count = 0
        self.selected_area = None
        self.mode = "Random Box"  # "Random Box", "Grid Scan", "Box Center", "Cursor"
        self.click_type = "Left"  # "Left", "Right", "Double"
        self.cps = 60
        self.show_hud = True
        self.humanizer = True
        self.dragging_slider = False
        self._dragging_win = False
        self._drag_root_x = 0
        self._drag_root_y = 0
        self._win_start_x = 80
        self._win_start_y = 80
        self._last_cursor = ""
        self._last_sub_key = None
        self._session_id = 0
        self._beeping = False
        self._cmd_queue = queue.SimpleQueue()

        # Kernel stop event & high-resolution waitable timer for near-0% CPU pacing
        self._stop_event = _kernel32.CreateEventW(None, True, False, None)
        self._wait_timer = _kernel32.CreateWaitableTimerExW(
            None, None, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS
        )
        if not self._wait_timer:
            self._wait_timer = _kernel32.CreateWaitableTimerW(None, True, None)
        self._wait_handles = (
            (wintypes.HANDLE * 2)(self._stop_event, self._wait_timer)
            if (self._stop_event and self._wait_timer)
            else None
        )

        self.c = tk.Canvas(self, width=self.W, height=self.H, bg="#040b1a", highlightthickness=0)
        self.c.pack(fill="both", expand=True)

        self.assets = {}
        self.ids = {}
        self.build_assets()
        self.init_canvas_items()

        self.c.bind("<ButtonPress-1>", self.on_down)
        self.c.bind("<B1-Motion>", self.on_move)
        self.c.bind("<ButtonRelease-1>", self.on_up)
        self.c.bind("<Motion>", self.on_hover)
        self.c.bind("<MouseWheel>", self.on_wheel)

        self.update_idletasks()
        self._hwnd = _user32.GetParent(self.winfo_id()) or self.winfo_id()
        apply_win11_glass(self._hwnd)

        self._listener = self.start_hotkeys()
        self.ui_heartbeat()

    def build_assets(self):
        # Background with iOS radial sapphire & violet ambient glows
        bg = Image.new("RGBA", (self.W, self.H), (5, 13, 30, 255))
        glow = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse((100, -30, 340, 190), fill=(14, 165, 233, 95))
        gd.ellipse((-50, 90, 170, 290), fill=(2, 132, 199, 75))
        gd.ellipse((40, 330, 300, 445), fill=(124, 58, 237, 85))
        bg = Image.alpha_composite(bg, glow.filter(ImageFilter.GaussianBlur(36)))

        d = ImageDraw.Draw(bg)
        # Outer Frosted Frame & Standby Glass Card
        d.rounded_rectangle(
            (8, 34, self.W - 8, self.H - 8),
            radius=22,
            fill=(10, 25, 52, 175),
            outline=(90, 175, 250, 95),
            width=1,
        )
        d.rounded_rectangle(
            (18, 44, self.W - 18, 122),
            radius=18,
            fill=(14, 42, 86, 165),
            outline=(80, 195, 255, 150),
            width=1,
        )

        # Glowing Lightning Orb
        orb = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        ImageDraw.Draw(orb).ellipse((30, 52, 92, 114), fill=(14, 165, 233, 135))
        bg = Image.alpha_composite(bg, orb.filter(ImageFilter.GaussianBlur(9)))
        d = ImageDraw.Draw(bg)
        d.ellipse((35, 57, 87, 109), fill=(8, 32, 70, 230), outline=(56, 189, 248, 240), width=2)

        # Glass Dividers
        d.line([(20, 256), (self.W - 20, 256)], fill=(255, 255, 255, 28), width=1)
        d.line([(20, 322), (self.W - 20, 322)], fill=(255, 255, 255, 28), width=1)
        self.assets["bg"] = ImageTk.PhotoImage(bg)

        # Pills & Switches
        self.assets["select_btn"] = make_glass_pill(284, 38, (6, 148, 242), (16, 48, 108), radius=19)
        self.assets["mode_active"] = make_glass_pill(90, 32, (14, 165, 233), (2, 105, 195), radius=11)
        self.assets["mode_idle"] = make_glass_pill(90, 32, (16, 34, 66), (14, 28, 56), radius=11, border_alpha=75)
        self.assets["cps_pill"] = make_glass_pill(72, 22, (15, 34, 68), (12, 28, 56), radius=11, border_alpha=95)
        self.assets["engage_idle"] = make_glass_pill(284, 40, (6, 160, 248), (132, 62, 246), radius=20)
        self.assets["engage_active"] = make_glass_pill(284, 40, (244, 63, 94), (190, 18, 60), radius=20)

        sw_on = Image.new("RGBA", (38, 20), (0, 0, 0, 0))
        ImageDraw.Draw(sw_on).rounded_rectangle((0, 0, 37, 19), radius=10, fill=(14, 165, 233, 255))
        ImageDraw.Draw(sw_on).ellipse((20, 2, 35, 17), fill=(255, 255, 255, 255))
        self.assets["sw_on"] = ImageTk.PhotoImage(sw_on)

        sw_off = Image.new("RGBA", (38, 20), (0, 0, 0, 0))
        ImageDraw.Draw(sw_off).rounded_rectangle(
            (0, 0, 37, 19), radius=10, fill=(15, 30, 58, 220), outline=(90, 130, 180, 90)
        )
        ImageDraw.Draw(sw_off).ellipse((3, 2, 18, 17), fill=(148, 163, 184, 255))
        self.assets["sw_off"] = ImageTk.PhotoImage(sw_off)

    def init_canvas_items(self):
        c = self.c
        c.create_image(0, 0, image=self.assets["bg"], anchor="nw")

        # Header Bar (y: 0..34)
        c.create_polygon(16, 23, 23, 9, 30, 23, 26, 23, 23, 15, 20, 23, fill="#38bdf8", outline="#0284c7")
        c.create_text(38, 16, text="Aero Glass Clicker", fill="#f8fafc", font=("Segoe UI", 10, "bold"), anchor="w")
        self.ids["min_btn"] = c.create_text(276, 16, text="—", fill="#94a3b8", font=("Segoe UI", 11, "bold"))
        c.create_text(300, 16, text="✕", fill="#94a3b8", font=("Segoe UI", 10, "bold"))

        # 1. Standby Card (y: 44..122) - Click orb to cycle Left/Right/Double
        c.create_polygon(63, 70, 54, 84, 61, 84, 58, 96, 69, 80, 62, 80, fill="#ffffff")
        self.ids["dot"] = c.create_oval(108, 66, 120, 78, fill="#22c55e", outline="")
        self.ids["title"] = c.create_text(
            127, 72, text="Standby", fill="#ffffff", font=("Segoe UI", 14, "bold"), anchor="w"
        )
        self.ids["sub"] = c.create_text(
            108, 96, text="Ready to click... (Left)", fill="#cbd5e1", font=("Segoe UI", 9), anchor="w"
        )

        # 2. Select Screen Area Button (x:18..302, y:132..170)
        c.create_image(18, 132, image=self.assets["select_btn"], anchor="nw")
        c.create_polygon(78, 144, 78, 158, 82, 154, 85, 160, 87, 158, 84, 152, 89, 152, fill="#ffffff")
        self.ids["area_txt"] = c.create_text(
            162, 151, text="Select Screen Area", fill="#ffffff", font=("Segoe UI", 10, "bold")
        )
        c.create_text(282, 151, text="⌄", fill="#e2e8f0", font=("Segoe UI", 11, "bold"))

        # 3. Click Targeting Mode (y: 182..246)
        c.create_oval(20, 186, 32, 198, outline="#ffffff", width=1.5)
        c.create_oval(24, 190, 28, 194, fill="#ffffff", outline="")
        c.create_text(40, 192, text="Click Targeting Mode", fill="#f8fafc", font=("Segoe UI", 10, "bold"), anchor="w")

        self.mode_positions = [("Random Box", 18), ("Grid Scan", 115), ("Box Center", 212)]
        for name, mx in self.mode_positions:
            img = self.assets["mode_active" if self.mode == name else "mode_idle"]
            self.ids[f"pill_{name}"] = c.create_image(mx, 210, image=img, anchor="nw")
            c.create_text(mx + 45, 226, text=name, fill="#ffffff", font=("Segoe UI", 8, "bold"))

        # 4. Click Velocity Slider (10..300 CPS in 10 CPS steps, y: 262..320)
        c.create_polygon(26, 265, 20, 274, 25, 274, 23, 282, 31, 271, 26, 271, fill="#ffffff")
        c.create_text(38, 273, text="Click Velocity", fill="#f8fafc", font=("Segoe UI", 10, "bold"), anchor="w")
        c.create_image(230, 262, image=self.assets["cps_pill"], anchor="nw")
        self.ids["cps_txt"] = c.create_text(
            266, 273, text=f"{self.cps} CPS ⌄", fill="#ffffff", font=("Segoe UI", 8, "bold")
        )

        # 10 CPS Tick Marks & Scale Labels (10 .. 300)
        for val in range(self.MIN_CPS, self.MAX_CPS + 1, self.CPS_STEP):
            tx = self.cps_to_x(val)
            if val in self.SCALE_LABELS:
                tick_col = "#7dd3fc" if val == self.MIN_CPS else "#64748b"
                lbl_col = "#7dd3fc" if val == self.MIN_CPS else "#94a3b8"
                c.create_line(tx, self.TRACK_Y + 6, tx, self.TRACK_Y + 10, fill=tick_col, width=1)
                c.create_text(tx, self.TRACK_Y + 17, text=str(val), fill=lbl_col, font=("Segoe UI", 7, "bold"))
            else:
                c.create_line(tx, self.TRACK_Y + 6, tx, self.TRACK_Y + 8, fill="#334155", width=1)

        c.create_line(
            self.TRACK_X1, self.TRACK_Y, self.TRACK_X2, self.TRACK_Y, fill="#162a4a", width=6, capstyle="round"
        )
        kx = self.cps_to_x(self.cps)
        self.ids["track"] = c.create_line(
            self.TRACK_X1, self.TRACK_Y, kx, self.TRACK_Y, fill="#38bdf8", width=6, capstyle="round"
        )
        self.ids["knob"] = c.create_oval(
            kx - 7, self.TRACK_Y - 7, kx + 7, self.TRACK_Y + 7, fill="#ffffff", outline="#38bdf8", width=2
        )

        # 5. Toggles (y: 328..371)
        c.create_oval(20, 333, 34, 343, outline="#ffffff", width=1.5)
        c.create_oval(25, 336, 29, 340, fill="#ffffff", outline="")
        c.create_text(42, 338, text="Show Target HUD", fill="#f1f5f9", font=("Segoe UI", 9, "bold"), anchor="w")
        self.ids["sw_hud"] = c.create_image(262, 328, image=self.assets["sw_on"], anchor="nw")

        c.create_polygon(27, 353, 33, 356, 32, 364, 27, 369, 22, 364, 21, 356, outline="#ffffff", fill="", width=1.5)
        c.create_text(42, 361, text="Humanizer", fill="#f1f5f9", font=("Segoe UI", 9, "bold"), anchor="w")
        self.ids["sw_hum"] = c.create_image(262, 351, image=self.assets["sw_on"], anchor="nw")

        # 6. Master Engage Button (x:18..302, y:378..418)
        self.ids["engage_img"] = c.create_image(18, 378, image=self.assets["engage_idle"], anchor="nw")
        self.ids["engage_txt"] = c.create_text(
            160, 398, text="▶   ENGAGE CLICKER  [F6]", fill="#ffffff", font=("Segoe UI", 10, "bold")
        )

    def cps_to_x(self, cps):
        clamped = max(self.MIN_CPS, min(self.MAX_CPS, cps))
        ratio = (clamped - self.MIN_CPS) / float(self.MAX_CPS - self.MIN_CPS)
        return int(round(self.TRACK_X1 + ratio * (self.TRACK_X2 - self.TRACK_X1)))

    def _format_sub(self):
        if self.is_clicking or self.click_count:
            return f"{self.click_count:,} clicks • {self.cps} CPS ({self.click_type})"
        return f"Ready to click... ({self.click_type})"

    def _sync_sub_text(self):
        key = (self.is_clicking, self.click_count, self.cps, self.click_type)
        if key != self._last_sub_key:
            self._last_sub_key = key
            self.c.itemconfig(self.ids["sub"], text=self._format_sub())

    def update_velocity_ui(self):
        c = self.c
        c.itemconfig(self.ids["cps_txt"], text=f"{self.cps} CPS ⌄")
        kx = max(self.TRACK_X1, min(self.TRACK_X2, self.cps_to_x(self.cps)))
        c.coords(self.ids["track"], self.TRACK_X1, self.TRACK_Y, kx, self.TRACK_Y)
        c.coords(self.ids["knob"], kx - 7, self.TRACK_Y - 7, kx + 7, self.TRACK_Y + 7)
        self._sync_sub_text()

    def refresh_ui(self):
        c = self.c
        c.itemconfig(self.ids["dot"], fill="#38bdf8" if self.is_clicking else "#22c55e")
        c.itemconfig(self.ids["title"], text="Active" if self.is_clicking else "Standby")
        self._sync_sub_text()

        if self.mode == "Cursor":
            c.itemconfig(self.ids["area_txt"], text="Mode: Follow Mouse Cursor")
        elif self.selected_area:
            x1, y1, x2, y2 = self.selected_area
            c.itemconfig(self.ids["area_txt"], text=f"Area: {x2 - x1}×{y2 - y1} px")
        else:
            c.itemconfig(self.ids["area_txt"], text="Select Screen Area")

        for name, _ in self.mode_positions:
            c.itemconfig(
                self.ids[f"pill_{name}"], image=self.assets["mode_active" if self.mode == name else "mode_idle"]
            )

        self.update_velocity_ui()
        c.itemconfig(self.ids["sw_hud"], image=self.assets["sw_on" if self.show_hud else "sw_off"])
        c.itemconfig(self.ids["sw_hum"], image=self.assets["sw_on" if self.humanizer else "sw_off"])
        c.itemconfig(self.ids["engage_img"], image=self.assets["engage_active" if self.is_clicking else "engage_idle"])
        c.itemconfig(
            self.ids["engage_txt"],
            text="⏹   DISENGAGE  [F6 / ESC]" if self.is_clicking else "▶   ENGAGE CLICKER  [F6]",
        )

    # ---------------- INTERACTION HANDLERS ----------------
    def toggle_mini_bar(self):
        self.is_mini = not self.is_mini
        self.geometry(f"{self.W}x{self.MINI_H if self.is_mini else self.H}")
        self.c.itemconfig(self.ids["min_btn"], text="□" if self.is_mini else "—")

    def on_hover(self, e):
        x, y = e.x, e.y
        interactive = (
            (y <= 34 and x >= 264)
            or (35 <= x <= 87 and 57 <= y <= 109)
            or (18 <= x <= 302 and 132 <= y <= 170)
            or (210 <= y <= 242 and any(mx <= x <= mx + 90 for _, mx in self.mode_positions))
            or (230 <= x <= 302 and 260 <= y <= 286)
            or (14 <= x <= 306 and 286 <= y <= 320)
            or (255 <= x <= 305 and 325 <= y <= 373)
            or (18 <= x <= 302 and 378 <= y <= 418)
        )
        cur = "hand2" if interactive else ""
        if cur != self._last_cursor:
            self._last_cursor = cur
            self.c.config(cursor=cur)

    def on_down(self, e):
        x, y = e.x, e.y
        if y <= 34:
            if x >= 290:
                self.quit_app()
                return
            if 264 <= x < 290:
                self.toggle_mini_bar()
                return
            self._drag_root_x, self._drag_root_y = e.x_root, e.y_root
            self._win_start_x, self._win_start_y = self.winfo_x(), self.winfo_y()
            self._dragging_win = True
            return

        # Clicking the Lightning Orb (35..87, 57..109) cycles Left / Right / Double click
        if 35 <= x <= 87 and 57 <= y <= 109:
            types = ("Left", "Right", "Double")
            self.click_type = types[(types.index(self.click_type) + 1) % 3]
            self.refresh_ui()
            return

        # Select Screen Area bar (18..302, 132..170) - Right chevron toggles Cursor mode
        if 18 <= x <= 302 and 132 <= y <= 170:
            if x >= 268:
                self.mode = "Cursor" if self.mode != "Cursor" else "Random Box"
                self.refresh_ui()
            else:
                self.open_area_selector()
            return

        # Mode Pills (210..242)
        if 210 <= y <= 242:
            for name, mx in self.mode_positions:
                if mx <= x <= mx + 90:
                    self.mode = name
                    self.refresh_ui()
                    return

        # CPS Preset Pill (230..302, 260..286)
        if 230 <= x <= 302 and 260 <= y <= 286:
            next_preset = next((p for p in self.CPS_PRESETS if p > self.cps), self.CPS_PRESETS[0])
            self.cps = next_preset
            self.update_velocity_ui()
            return

        # Velocity Slider (14..306, 286..320)
        if 14 <= x <= 306 and 286 <= y <= 320:
            self.dragging_slider = True
            self.set_cps_from_x(x, fine=bool(e.state & 0x0001))
            return

        # Toggles
        if 255 <= x <= 305 and 325 <= y <= 349:
            self.show_hud = not self.show_hud
            self.hud.show(self.selected_area) if (self.show_hud and self.selected_area) else self.hud.hide()
            self.refresh_ui()
            return
        if 255 <= x <= 305 and 350 <= y <= 373:
            self.humanizer = not self.humanizer
            self.refresh_ui()
            return

        # Engage Button (18..302, 378..418)
        if 18 <= x <= 302 and 378 <= y <= 418:
            self.toggle_clicking()

    def on_move(self, e):
        if self._dragging_win:
            nx = self._win_start_x + (e.x_root - self._drag_root_x)
            ny = self._win_start_y + (e.y_root - self._drag_root_y)
            _user32.SetWindowPos(self._hwnd, 0, nx, ny, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
        elif self.dragging_slider:
            self.set_cps_from_x(e.x, fine=bool(e.state & 0x0001))

    def on_up(self, e):
        self._dragging_win = False
        self.dragging_slider = False

    def on_wheel(self, e):
        if 258 <= e.y <= 321:
            step = 1 if (e.state & 0x0001) else self.CPS_STEP
            delta = step if e.delta > 0 else -step
            new_cps = max(self.MIN_CPS, min(self.MAX_CPS, self.cps + delta))
            if new_cps != self.cps:
                self.cps = new_cps
                self.update_velocity_ui()

    def set_cps_from_x(self, x, fine=False):
        ratio = max(0.0, min(1.0, (x - self.TRACK_X1) / float(self.TRACK_X2 - self.TRACK_X1)))
        raw = self.MIN_CPS + ratio * (self.MAX_CPS - self.MIN_CPS)
        if fine:
            new_cps = int(round(raw))
        else:
            new_cps = int(round(raw / self.CPS_STEP) * self.CPS_STEP)
        new_cps = max(self.MIN_CPS, min(self.MAX_CPS, new_cps))
        if new_cps != self.cps:
            self.cps = new_cps
            self.update_velocity_ui()

    # ---------------- AREA SELECTOR & CLICK WORKER ----------------
    def open_area_selector(self):
        if self.is_clicking:
            self.stop_clicking()
        self.hud.hide()
        self.withdraw()
        self.after(70, lambda: ScreenAreaSelector(self, self.on_area_selected))

    def on_area_selected(self, coords):
        self.deiconify()
        self._hwnd = _user32.GetParent(self.winfo_id()) or self.winfo_id()
        apply_win11_glass(self._hwnd)
        if coords:
            self.selected_area = coords
            if self.mode == "Cursor":
                self.mode = "Random Box"
            if self.show_hud:
                self.hud.show(coords)
        self.refresh_ui()

    def _play_cue(self, freq, ms):
        if self._beeping:
            return
        self._beeping = True

        def _beep():
            try:
                winsound.Beep(freq, ms)
            except Exception:
                pass
            finally:
                self._beeping = False

        threading.Thread(target=_beep, daemon=True).start()

    def _signal_stop(self):
        self.is_clicking = False
        if self._stop_event:
            _kernel32.SetEvent(self._stop_event)

    def toggle_clicking(self):
        self.stop_clicking() if self.is_clicking else self.start_clicking()

    def start_clicking(self):
        if self.is_clicking:
            return
        if self.mode != "Cursor" and not self.selected_area:
            self.open_area_selector()
            return
        self._session_id += 1
        sid = self._session_id
        if self._stop_event:
            _kernel32.ResetEvent(self._stop_event)
        self.click_count = 0
        self.is_clicking = True
        self._play_cue(950, 65)
        self.refresh_ui()
        threading.Thread(target=self.click_worker, args=(sid,), daemon=True).start()

    def stop_clicking(self):
        was_active = self.is_clicking
        self._signal_stop()
        if was_active:
            self._play_cue(520, 85)
        self.refresh_ui()

    def _wait_remaining(self, rem_sec):
        if rem_sec <= 0.00025:
            return False
        if self._wait_handles:
            dt = ctypes.c_int64(-int(rem_sec * 10_000_000))
            _kernel32.SetWaitableTimer(self._wait_timer, ctypes.byref(dt), 0, None, None, False)
            res = _kernel32.WaitForMultipleObjects(2, self._wait_handles, False, 2000)
            return res == WAIT_OBJECT_0
        time.sleep(rem_sec)
        return not self.is_clicking

    def click_worker(self, session_id):
        gx = gy = 0
        last_area = None
        pt = wintypes.POINT()
        rand_int = random.randint
        rand_uni = random.uniform
        perf = time.perf_counter
        send_input = _user32.SendInput
        set_cursor = _user32.SetCursorPos
        get_cursor = _user32.GetCursorPos

        next_t = perf()
        while self.is_clicking and session_id == self._session_id:
            cps = max(self.MIN_CPS, self.cps)
            mode = self.mode
            area = self.selected_area

            if mode != "Cursor" and area:
                if area != last_area:
                    gx = gy = 0
                    last_area = area
                x1, y1, x2, y2 = area
                min_x = x1 + 3
                min_y = y1 + 3
                max_x = max(min_x, x2 - 3)
                max_y = max(min_y, y2 - 3)

                if mode == "Random Box":
                    set_cursor(rand_int(min_x, max_x), rand_int(min_y, max_y))
                elif mode == "Box Center":
                    cx = (x1 + x2) >> 1
                    cy = (y1 + y2) >> 1
                    if not get_cursor(ctypes.byref(pt)) or pt.x != cx or pt.y != cy:
                        set_cursor(cx, cy)
                elif mode == "Grid Scan":
                    step_x = max(6, (x2 - x1) // 8)
                    step_y = max(6, (y2 - y1) // 8)
                    tx = min(max_x, min_x + gx)
                    ty = min(max_y, min_y + gy)
                    set_cursor(tx, ty)
                    gx += step_x
                    if min_x + gx > max_x:
                        gx = 0
                        gy = 0 if (min_y + gy + step_y > max_y) else (gy + step_y)

            if not self.is_clicking or session_id != self._session_id:
                break

            pkt, pkt_len = _CLICK_PACKETS[self.click_type]
            send_input(pkt_len, pkt, _INPUT_SIZE)
            self.click_count += 1

            base_interval = 1.0 / cps
            delay = base_interval * rand_uni(0.86, 1.14) if (self.humanizer and cps < 200) else base_interval
            next_t += delay

            now = perf()
            max_lag = 0.025 if base_interval < 0.025 else base_interval * 2.0
            if next_t < now - max_lag:
                next_t = now + delay

            if self._wait_remaining(next_t - now):
                break

    def ui_heartbeat(self):
        while not self._cmd_queue.empty():
            try:
                cmd = self._cmd_queue.get_nowait()
            except queue.Empty:
                break
            if cmd == "start_ui":
                self.start_clicking()
            elif cmd == "stop_ui":
                self._play_cue(520, 85)
                self.refresh_ui()

        if self.is_clicking:
            self._sync_sub_text()

        self.after(50 if self.is_clicking else 25, self.ui_heartbeat)

    def start_hotkeys(self):
        def on_press(key):
            # Never touch Tcl/Tk from the WH_KEYBOARD_LL hook thread to avoid input lag
            if key == Key.f6:
                if self.is_clicking:
                    self._signal_stop()
                    self._cmd_queue.put("stop_ui")
                else:
                    self._cmd_queue.put("start_ui")
            elif key == Key.esc and self.is_clicking:
                self._signal_stop()
                self._cmd_queue.put("stop_ui")

        listener = KeyboardListener(on_press=on_press)
        listener.daemon = True
        listener.start()
        return listener

    def quit_app(self):
        self._signal_stop()
        if hasattr(self, "_listener") and self._listener:
            try:
                self._listener.stop()
            except Exception:
                pass
        self.hud.hide()
        for handle in (self._wait_timer, self._stop_event):
            if handle:
                try:
                    _kernel32.CloseHandle(handle)
                except Exception:
                    pass
        self._wait_timer = None
        self._stop_event = None
        self._wait_handles = None
        self.destroy()


if __name__ == "__main__":
    CompactAeroGlassClicker().mainloop()
