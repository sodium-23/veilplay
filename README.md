# mp-tui

A fast, mouse-friendly terminal UI (TUI) for browsing local video folders and launching media players (`mpv`, `vlc`, `ffplay`) with built-in stealth and history controls.

## Features

* **Folder-First Video Library:** Automatically scans your home directory (`~`) in the background and groups videos by folder, hiding empty or non-video folders.
* **Search, Filter & Sort:** Live search bar, format filter (`.mp4`, `.mkv`, `.webm`, `.avi`, `.mov`, etc.), and sorting by newest, largest, smallest, or name.
* **Mouse & Keyboard Support:** Click folders to open, click videos to play, or use keyboard shortcuts.
* **Multi-Player Support:** Switch between `mpv`, `vlc`, and `ffplay` from the top bar.
* **Stealth Mode:**
  * Stores history obfuscated in Base64 inside `~/.cache/.font_metrics.dat` instead of a plain-text file. *(Note: Base64 hides filenames from casual glances, not from determined inspection.)*
  * Passes `--no-resume-playback` to `mpv` so watch-later logs aren't saved.
  * Launches players completely detached and silent.
  * **Panic Wipe (`w`):** Instantly clears history and deletes the history file.
  * **Auto-Exit:** Optional toggle to close the TUI automatically after launching a video.

## Requirements

* Linux with Python 3 and `python3-venv`
* At least one supported media player: `mpv` (recommended), `vlc`, or `ffplay`

On Debian/Ubuntu/Linux Mint:
```bash
sudo apt install python3-venv mpv

## Quick Install (Ubuntu / Linux Mint / Debian)

Copy and paste this entire block into your terminal and press **Enter**:

```bash
sudo apt update && sudo apt install -y git python3-venv mpv && \
git clone [https://github.com/sodium-23/veilplay.git](https://github.com/sodium-23/veilplay.git) ~/veilplay && \
cd ~/veilplay && chmod +x setup.sh && ./setup.sh && \
source ~/.bashrc