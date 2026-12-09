"""System-tray icon for the background server.

Windows: notification area (next to the clock). Linux: AppIndicator / StatusNotifier (KDE, XFCE,
Cinnamon, GNOME with the "AppIndicator" extension) or the X tray. macOS: menu bar.

    Open SecondMe        (also a double-click on Windows)
    Start at login  [x]
    Quit SecondMe

No tray on this desktop (or SECONDME_NO_TRAY=1)? The server just runs without an icon.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

ICON = Path(__file__).parent / "web" / "static" / "brand" / "icon-512.png"


def available() -> bool:
    if os.environ.get("SECONDME_NO_TRAY", "").strip() in ("1", "true", "yes"):
        return False
    if os.name != "nt" and sys.platform != "darwin" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False  # no graphical session (SSH, systemd before login...)
    try:
        import pystray  # noqa: F401
        from PIL import Image  # noqa: F401
    except Exception:
        return False
    return ICON.exists()


def run(server, port: int) -> bool:
    """Serve with a tray icon: uvicorn in a thread, the icon's loop in the main thread (macOS needs that).
    Returns False (nothing started) when no tray is possible — the caller then runs the server itself."""
    from loguru import logger

    if not available():
        logger.info("No system tray on this desktop: running the background server without an icon")
        return False
    import pystray
    from PIL import Image

    from secondme.infrastructure.services import background

    thread = threading.Thread(target=server.run, name="secondme-server", daemon=True)

    def open_window(icon=None, item=None) -> None:
        background.open_window()

    def toggle_autostart(icon, item) -> None:
        background.set_autostart(not background.autostart_enabled())

    def quit_app(icon, item) -> None:
        server.should_exit = True
        icon.stop()

    icon = pystray.Icon(
        "SecondMe", Image.open(ICON), f"SecondMe — running in the background (port {port})",
        menu=pystray.Menu(
            pystray.MenuItem("Open SecondMe", open_window, default=True),
            pystray.MenuItem("Start at login", toggle_autostart, checked=lambda item: background.autostart_enabled()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit SecondMe", quit_app),
        ),
    )

    def os_popup(notification) -> None:  # warnings, errors and finished runs -> Windows / Linux pop-up
        if notification.level in ("warning", "error", "success"):
            try:
                icon.notify(notification.body[:200] or " ", notification.title[:63])
            except Exception:
                pass

    def setup(icon) -> None:
        icon.visible = True
        from secondme.application.notifications.service import Notifier

        Notifier.listeners.append(os_popup)
        logger.info(f"Tray icon shown ({type(icon).__module__})")

        def watch() -> None:  # server stopped from Settings > Stop: remove the icon too
            thread.join()
            icon.stop()

        threading.Thread(target=watch, name="secondme-tray-watch", daemon=True).start()

    thread.start()
    try:
        icon.run(setup=setup)
    except Exception as exc:  # the tray backend failed on this desktop: keep serving without an icon
        logger.warning(f"Tray icon unavailable ({exc}); SecondMe keeps running in the background")
        thread.join()
        return True
    server.should_exit = True
    thread.join(timeout=10)
    return True
