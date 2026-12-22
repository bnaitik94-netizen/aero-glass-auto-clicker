# Aero Glass Auto Clicker

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6?logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A sleek, high-precision **Windows 11 Liquid Glass** auto clicker built with Python, Win32 `SendInput`, and kernel high-resolution waitable timers. Designed for zero-allocation click dispatch, pixel-accurate high-DPI targeting, and a non-intrusive floating HUD.

---

## Features

- **Ultra-Low-Latency Win32 Input Engine**
  - Uses pre-built Win32 `SendInput` packets for zero-allocation mouse click dispatch.
  - Backed by Windows high-resolution waitable timers (`CREATE_WAITABLE_TIMER_HIGH_RESOLUTION`) for accurate timing from **10 to 300 CPS** (in 10 CPS steps).
- **Multiple Click Modes**
  - Cycle between **Left**, **Right**, and **Double** click directly from the status orb.
- **Click-Through Target Area HUD Overlay**
  - Drag to select any region on screen (supports multi-monitor virtual screens).
  - Non-activating, click-through overlay (`WS_EX_TRANSPARENT | WS_EX_NOACTIVATE`) highlights the active zone without stealing focus.
  - Press `ESC` or right-click to cancel selection.
- **Global Hotkey Control**
  - Toggle clicking anytime with **`[F6]`**, even when another app or game is focused.
- **High-DPI Locked & Windows 11 Glass Styling**
  - Per-monitor DPI awareness (`SetProcessDpiAwareness(2)`) ensures 1:1 physical pixel accuracy.
  - Smooth anti-aliased Tkinter + Pillow HUD with immersive dark mode and rounded DWM window corners.
- **One-Click Launcher**
  - `START.bat` automatically verifies Python, installs missing dependencies (`pillow`, `pynput`), and launches the HUD cleanly.

---

## Tech Stack

| Component | Technology |
| :--- | :--- |
| Language | Python 3.12+ |
| Input & Timing | Win32 API via `ctypes` (`SendInput`, `CreateWaitableTimerExW`, `dwmapi`) |
| UI & Rendering | `tkinter` + `Pillow` (PIL) |
| Global Hotkeys | `pynput` |

---

## Getting Started

### Prerequisites
- Windows 10 or Windows 11
- Python 3.12+ available in `PATH`

### Quick Launch
Double-click **`START.bat`**. It checks/installs `pillow` and `pynput` automatically and opens the floating HUD.

### Manual Run
```bash
pip install -r requirements.txt
python aero_glass_compact.py
```

---

## Controls

| Action | Control |
| :--- | :--- |
| Start / Stop clicking | `F6` or **ENGAGE CLICKER** button |
| Switch Left / Right / Double | Click the status orb |
| Select target area | Use **Click Targeting Mode** selector (`ESC` / right-click to cancel) |
| Adjust speed (10–300 CPS) | Drag the **Click Velocity** slider |

---

## Author

**Naitik Bobade** — [@bnaitik94-netizen](https://github.com/bnaitik94-netizen)

## License

Licensed under the [MIT License](LICENSE).
