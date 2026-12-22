# Changelog

All notable changes to **Aero Glass Auto Clicker** are documented in this file.

## [1.0.0] - 2026-12-22
### Added
- High-precision Win32 `SendInput` click engine with zero-allocation pre-built packets.
- High-resolution kernel waitable timer (`CREATE_WAITABLE_TIMER_HIGH_RESOLUTION`) for 10–300 CPS timing.
- Windows 11 Liquid Glass floating HUD with immersive dark mode and rounded DWM corners.
- Click-through target area HUD overlay (`TargetHudOverlay` + `ScreenAreaSelector`).
- Left, Right, and Double click modes with global `[F6]` hotkey toggle.
- High-DPI per-monitor awareness locking (`SetProcessDpiAwareness(2)`).
- One-click Windows launcher (`START.bat`) and `requirements.txt`.
