# Fedora Rice · Night Owl

Fedora Workstation, GNOME, and a quiet desktop: Super-to-search, a bottom dock, manual snapping on the main monitor, a top/bottom split on the portrait monitor, and matching blue panels for music, PC stats, and projects. Includes the desktop Kitty terminal, weather and spectrum panel, and the animated frog.

## Restore selectively

1. Install Kitty, GTK 3, Python GObject/Cairo and python-xlib (Fedora packages where available), PipeWire PulseAudio tools, and Noto Sans Mono. Spotify (Flatpak) is optional. The widgets run on XWayland.
2. Install the relevant GNOME extensions separately: Dash to Dock, Blur my Shell, Tiling Shell, Hide Top Bar, and Desktop Widgets. The Fedora background-logo extension is optional. Read `gnome/shell.dconf` as a reference; enable only extensions you have installed.
3. For an extension you want, back up its settings first (for example, `dconf dump /org/gnome/shell/extensions/tilingshell/ > ~/tilingshell-before.dconf`). Then load the matching file: `dconf load /org/gnome/shell/extensions/tilingshell/ < gnome/tilingshell.dconf`. In Tiling Shell, check which monitor gets each layout. The captured layouts assume a landscape primary and portrait secondary.
4. The other dconf files map to `/org/gnome/desktop/wm/keybindings/`, `/org/gnome/desktop/peripherals/mouse/`, `/org/gnome/mutter/`, and `/org/gnome/desktop/interface/`. Review before loading. Ctrl+Super+Left/Right switches workspaces; Super+Shift+F toggles fullscreen.
5. Back up existing Kitty settings. Copy the two files under `kitty/` into `~/.config/kitty/` and the four Python files into `~/.local/opt/nightowl-desktop/`. Test them individually from a terminal with `python3 ~/.local/opt/nightowl-desktop/<name>.py`. To start them at login, add one user autostart desktop entry per script, with its absolute path under your home folder. The widget sizes and coordinates are tuned for the original desktop; adjust them for a smaller display.

The optional weather panel takes `NIGHTOWL_WEATHER_LAT`, `NIGHTOWL_WEATHER_LON`, and `NIGHTOWL_WEATHER_CITY` from its local environment. The Projects widget reads a local Notion snapshot. Its live data, credentials, and sync automation are not included. If you have permission to access your Notion board, you can supply a local `~/.local/share/nightowl-projects/snapshot.json` with version 1, a dashboard URL, and a projects array; see `widgets/projects.py` for the accepted fields. Keep that file out of Git.

The wallpaper image and display hardware IDs are excluded. Set the wallpaper locally in GNOME Settings and configure orientation, scaling and refresh per monitor there. This is a desktop configuration backup, not a full machine image or automatic installer.
