# Stage Weaver — Cross-Platform Desktop Launcher

One core script (`launch.py`, stdlib-only) + three thin platform shells.
All shells delegate to `launch.py`, which locates the project env
(relative to this directory — no machine paths in the core) and execs the
`stage-weaver` entry point. Missing env -> GUI alert, never silent.

## macOS

Copy the bundle into a location Spotlight/Dock/Launchpad can see:

    cp -R "macos/Stage Weaver.app" ~/Applications/

The bundle script hard-codes one path (LAUNCHER) — adjust it when the
project tree lives somewhere else. Icon: system default for now.

## Linux

1. Check the `Exec=` path in `linux/Stage Weaver.desktop` matches the
   project location on that machine (default: /srv/share/dev/tools/usd/...).
2. Install:

       cp "linux/Stage Weaver.desktop" ~/.local/share/applications/
       update-desktop-database ~/.local/share/applications/

## Windows (template, untested)

Copy `windows/StageWeaver.bat` anywhere, then edit `LAUNCHER` inside to
the absolute path of `launcher/launch.py` on that machine. Create a .lnk
from the .bat for Start-menu/pinning use.

## Verification

    /usr/bin/python3 launcher/launch.py --smoke-test   # window opens and quits
    /usr/bin/python3 launcher/launch.py --version
