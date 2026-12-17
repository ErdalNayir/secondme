"""SecondMe desktop launcher.

Starts the FastAPI server on 127.0.0.1 in a background thread and shows the
UI in a native window (pywebview: WebView2 on Windows, WebKit on macOS,
GTK/Qt on Linux). Falls back to your default browser when no native
webview is available.

    secondme               # native window (starts the background server if it isn't running)
    secondme --browser     # open in the default browser instead
    secondme --background  # background server only, no window/console (start at login, MCP, hooks)
    secondme --headless    # server in this console (Ctrl+C to stop)
    secondme --port 9000

The window does not own the server: closing it leaves SecondMe running in the background, so
Claude Code, VS Code and other assistants keep their memory. Stop it in Settings > Background.
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

APP_ICON = Path(__file__).parent / "web" / "static" / "brand" / "app.ico"


def _windows_app_id() -> None:
    """Windows: SecondMe is its own app in the taskbar (its own icon and group), not python.exe."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SecondMe.Desktop")
        except Exception:
            pass


def _windows_window_icon(title: str) -> None:
    """Windows: put SecondMe's icon on its window (title bar and taskbar); pywebview uses python.exe's."""
    if sys.platform != "win32" or not APP_ICON.exists():
        return
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.FindWindowW.restype = wintypes.HWND
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                      wintypes.UINT]
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        hwnd = user32.FindWindowW(None, title)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not hwnd or pid.value != os.getpid():  # only our own window
            return
        wm_seticon, image_icon, load_from_file = 0x0080, 1, 0x0010
        for which, metric in ((1, 11), (0, 49)):  # ICON_BIG at SM_CXICON, ICON_SMALL at SM_CXSMICON
            size = user32.GetSystemMetrics(metric)
            icon = user32.LoadImageW(None, str(APP_ICON), image_icon, size, size, load_from_file)
            if icon:
                user32.SendMessageW(hwnd, wm_seticon, which, icon)
    except Exception:
        pass


def _ensure_std_streams() -> None:
    """Windowed (no-console) builds have no stdout/stderr; logging libraries need one."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")  # noqa: SIM115


def _is_secondme(port: int) -> bool:
    from secondme.infrastructure.services.background import is_running

    return is_running(f"http://127.0.0.1:{port}")


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex(("127.0.0.1", port)) != 0


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _start_server(port: int):
    import uvicorn

    from secondme.api.app import create_app

    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_config=None, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="secondme-server", daemon=True)
    thread.start()
    deadline = time.time() + 30
    while time.time() < deadline:
        if _is_secondme(port):
            return server, thread
        if not thread.is_alive():
            break
        time.sleep(0.15)
    raise RuntimeError("SecondMe server did not start — see the logs in ~/.secondme/logs")


def _run_background(port: int, with_tray: bool = True) -> int:
    """Foreground uvicorn with no UI: the process IS the background service."""
    import uvicorn

    from secondme.api.app import create_app
    from secondme.infrastructure.services import background

    lock = background.acquire_instance_lock()
    if lock is None or _is_secondme(port):
        return 0  # another background server is starting or running: single instance
    if not _port_free(port):
        print(f"Port {port} is used by another program — set PORT or free it.", file=sys.stderr)
        return 1
    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_config=None,
                                           log_level="warning"))

    def stop() -> None:
        server.should_exit = True

    background.STOP_SERVER = stop
    background.RUNNING_PORT = port
    background.write_pid()
    try:
        from secondme import tray

        if not (with_tray and tray.run(server, port)):  # tray icon when the desktop has one
            server.run()
    finally:
        background.clear_pid()
        lock.close()
    return 0


def _attach_or_start(port: int):
    """Use the running background server, or start one (detached); fall back to an in-process server."""
    from secondme.infrastructure.services import background

    url = f"http://127.0.0.1:{port}"
    if _is_secondme(port):
        background.restart_if_outdated(url)  # an update arrived: don't keep serving old code
        return port, None, None
    if _port_free(port):
        try:
            if background.ensure_running(url, wait=30):
                return port, None, None
        except OSError as exc:
            print(f"Could not start the background server ({exc}); running inside the window.", file=sys.stderr)
    port = port if _port_free(port) else _free_port()
    server, thread = _start_server(port)
    return port, server, thread


def main(argv: list[str] | None = None) -> int:
    _ensure_std_streams()
    from secondme.infrastructure.config.settings import settings

    parser = argparse.ArgumentParser(prog="secondme", description="SecondMe — your personal AI second brain")
    parser.add_argument("--browser", action="store_true", help="open in the default browser instead of a native window")
    parser.add_argument("--headless", action="store_true", help="run the server in this console (Ctrl+C to stop)")
    parser.add_argument("--background", action="store_true", help="background server only: no window, no console")
    parser.add_argument("--no-tray", action="store_true", help="with --background: no system-tray icon")
    parser.add_argument("--port", type=int, default=settings.PORT)
    args = parser.parse_args(argv)

    if args.background:
        return _run_background(args.port, with_tray=not args.no_tray)
    server = thread = None
    port = args.port
    if args.headless:
        if not _is_secondme(port):
            port = port if _port_free(port) else _free_port()
            server, thread = _start_server(port)
    else:
        port, server, thread = _attach_or_start(port)
    url = f"http://127.0.0.1:{port}/"

    use_browser = args.browser
    if not use_browser and not args.headless:
        try:
            import webview

            _windows_app_id()
            # text_select: pywebview disables text selection by default — users must be able to copy answers
            window = webview.create_window("SecondMe", url, width=1320, height=860, min_size=(820, 560), text_select=True)
            window.events.shown += lambda: _windows_window_icon("SecondMe")
            # Keep the window's browser cache with the rest of SecondMe's data. icon: Linux (GTK / Qt).
            webview.start(private_mode=False, storage_path=str(settings.home_dir / "webview"), icon=str(APP_ICON))
        except Exception as exc:  # no native webview backend on this system
            print(f"Native window unavailable ({exc}); opening the browser instead.", file=sys.stderr)
            use_browser = True

    if use_browser or args.headless:
        if use_browser:
            webbrowser.open(url)
        print(f"SecondMe is running at {url}" + ("  (Ctrl+C to quit)" if thread else "  (background server)"))
        try:
            while thread is not None and thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass

    if server is not None:
        server.should_exit = True
        thread.join(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
