<p align="center">
  <img src="docs/logo.png" width="420" alt="Xenoblade Chronicles 2">
</p>

<h1 align="center">XC2-PC-PORT</h1>

<p align="center">
  <strong>Xenoblade Chronicles 2 — Switch 2 Edition (v3.0.1)</strong><br>
  Native static-recompilation PC port for <b>Linux x86_64</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Linux-AppImage%20x86__64-0f766e?style=for-the-badge&logo=linux&logoColor=white" alt="Linux AppImage">
  <img src="https://img.shields.io/badge/Windows-coming%20later-6b7280?style=for-the-badge&logo=windows&logoColor=white" alt="Windows: coming later">
</p>

---

## Important: you need your own copy of the game

> [!IMPORTANT]
> **No copy of the game is provided here.** This repository contains no ROMs, dumps, keys, `.nup`/`.nsp`/`.xci` files, game executables, textures, models, audio or video. Do not ask for them.
>
> **You must own a legal copy of *Xenoblade Chronicles 2 — Switch 2 Edition (v3.0.1)*** and dump it yourself from your own console. The installer works only on **your own** dump, locally on **your own** machine: it extracts the files, lifts the code and builds the executable there. If you do not own the game, this project is of no use to you.
>
> We do not support, help with or condone piracy. Do not ask for game files in the issues.

---

## About

This is a native **Linux x86_64** port of *Xenoblade Chronicles 2 — Switch 2 Edition (v3.0.1)*, built by statically recompiling the original ARM64 code to C++ on top of a custom Vulkan / SDL3 runtime. **Only Linux is supported for now**; Windows may come later.

## Features

| Category | Details |
| :--- | :--- |
| **Performance** | Native Vulkan, 60 FPS, triple buffering, with **NVIDIA DLSS 4** or **AMD FidelityFX FSR 3.1** upscaling (picked automatically for your GPU). |
| **Shaders** | 12,137 shaders translated to SPIR-V and validated, with a persistent pipeline cache. |
| **In-game menu (`ESC`)** | Settings menu themed in crimson red with emerald accents, with gamepad and mouse navigation and live settings. |
| **Save editor** | Edit money, Core Crystals and Overdrive protocols in `bf2savefile.sav` from the launcher (automatic backup first). |
| **Mods and saves** | Mod manager (enable/disable, import) and save manager (backup, restore, import) in the launcher. |
| **Installer** | Portable `.AppImage` for Arch, CachyOS, Kubuntu, Ubuntu and Debian. Creates a desktop shortcut with the game's logo. |
| **Auto-updater** | The launcher checks **GitHub Releases** on start and updates in one click, keeping your `dump/`, `save/` and settings. |

---

## What is in this repository, and what is not

- **This repository:** installer, recompilation tools, scripts, configuration and artwork.
- **Not included:** shaders, translated game text, built binaries and anything else taken from the game.
- **AppImage builds ([Releases](https://github.com/leitoga/XC2-PC-PORT/releases/latest)):** `Xenoblade2-Switch2-Port-x86_64.AppImage` additionally bundles 12,137 shaders translated from the game and a Spanish translation of the game text. They are derived from the game and belong to its owners. They do not contain the game itself, and **you still need your own dump**.

> [!WARNING]
> **This game cannot be built from this repository alone yet.** The modified runtime source is missing: only its headers are here. It will be added if it is recovered.

## Install

1. Download `Xenoblade2-Switch2-Port-x86_64.AppImage` from [Releases](https://github.com/leitoga/XC2-PC-PORT/releases/latest), make it executable (`chmod +x Xenoblade2-Switch2-Port-x86_64.AppImage`) and run it.
2. Select **your own** `.nup` file or extracted dump folder, the install folder and the game language, then click **Install**.
3. When the local build finishes, click **Play**.

## Requirements

- **OS:** Linux x86_64 with a **Vulkan 1.3+** capable GPU (NVIDIA RTX recommended for DLSS 4; AMD and Intel use FSR 3.1).
- **During installation:** `clang++`, `lld`, `cmake` and `python3`.
- **Disk space:** about 35-45 GB free (extracted dump plus local build).
- **A legal copy of the game, dumped by you.**

## Controls

- **In-game options:** `ESC`, or `Minus` + `Plus` on a gamepad.
- **Menu navigation:** left stick or D-Pad, `A`/`B`, mouse or keyboard.
- **Shortcuts:** `F10` toggles the FPS counter, `F11` or `Alt+Enter` toggles fullscreen, `F12` takes a screenshot.

---

## Repository layout

```text
XC2-PC-PORT/
├── installer/    # Graphical launcher (web UI + Python backend) and auto-updater
├── recomp/       # ARM64 -> C++ lifter
├── runtime-src/  # Vulkan / NVN / SDL3 runtime headers
├── scripts/      # Extraction, build and link scripts (Linux)
├── src/          # Game entry point (xc2_boot.cpp) and platform shims
├── sites/        # Recompilation site tables
└── run/          # Launcher script, configuration and menu assets
```

---

## Legal notice

This is an independent, unofficial project for interoperability and preservation purposes. It is **not affiliated with, endorsed by or sponsored by Nintendo or Monolith Soft**. *Xenoblade Chronicles* and all related names, logos and characters are trademarks or copyrighted works of their respective owners. The project logo is unofficial.

You are solely responsible for owning a legal copy of the game and for complying with the laws that apply to you.

## Credits and license

- Based on [weile10000/xc2-ns2-recomp](https://github.com/weile10000/xc2-ns2-recomp) and the projects listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Licensed under the **GNU GPL v3**, see [LICENSE](LICENSE). Some parts use other licenses, see the notices.
- The Spanish translation in the AppImage is based on the *Xenoblade 2 Retranslation Patch (Switch 2 Edition)* by **rsc-pl** (GBAtemp). It is not stored in this repository.
