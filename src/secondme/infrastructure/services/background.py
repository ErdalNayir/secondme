"""SecondMe as a background service on this computer.

* `secondme --background` runs the server with no window (single instance: the port is the lock).
* Start at login: Windows Run key (HKCU, no admin), macOS LaunchAgent, Linux XDG autostart entry.
* `ensure_running()`: MCP server / hooks start the background server themselves when it is down,
  so Claude Code, VS Code and other assistants work even if you never opened the app.

Only loopback servers are started this way; a remote (team) server is never touched.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

APP_ID = "SecondMe"
MAC_LABEL = "com.secondme.server"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
# Set by `secondme --background`: stops this process's server (used by Settings > Stop).
STOP_SERVER = None
RUNNING_PORT: int | None = None  # the port `secondme --background` listens on


# ---------------------------------------------------------------- process

def home_dir() -> Path:
    path = Path(os.environ.get("SECONDME_HOME") or Path.home() / ".secondme").expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def pid_file() -> Path:
    return home_dir() / "server.pid"


def is_running(server_url: str, timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(f"{server_url.rstrip('/')}/health", timeout=timeout) as response:
            return response.status == 200 and json.loads(response.read() or b"{}").get("service") == APP_ID
    except Exception:
        return False


def is_local(server_url: str) -> bool:
    return (urlparse(server_url).hostname or "") in LOOPBACK


def _app_command() -> list[str]:
    """This installation's launcher with no console window (packaged exe or pythonw -m secondme.desktop)."""
    if getattr(sys, "frozen", False):  # packaged app
        return [sys.executable]
    python = Path(sys.executable)
    if os.name == "nt" and python.name.lower() == "python.exe" and (python.parent / "pythonw.exe").exists():
        python = python.parent / "pythonw.exe"  # no console window
    return [str(python), "-m", "secondme.desktop"]


def launch_command() -> list[str]:
    """How to start the background server from this installation (no window, no console)."""
    return _app_command() + ["--background"]


def open_window() -> None:
    """Open the SecondMe window (tray > Open); it attaches to the running background server."""
    _detached(_app_command())


def spawn(port: int | None = None) -> None:
    """Start the background server detached from the caller (it outlives Claude Code, the window...)."""
    _detached(launch_command() + ([f"--port={port}"] if port else []))


def _detached(command: list[str]) -> None:
    options: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
                     "close_fds": True, "cwd": str(home_dir())}
    if os.name == "nt":
        options["creationflags"] = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
                                    | subprocess.CREATE_NO_WINDOW)
    else:
        options["start_new_session"] = True
    subprocess.Popen(command, **options)  # noqa: S603 - our own executable


def ensure_running(server_url: str, wait: float = 25.0) -> bool:
    """True when the server answers; starts a local one if needed (never a remote one)."""
    if is_running(server_url):
        return True
    if not is_local(server_url):
        return False
    spawn(urlparse(server_url).port)
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if is_running(server_url):
            return True
        time.sleep(0.3)
    return False


def acquire_instance_lock():
    """Exclusive lock held for the background server's lifetime (None = another one is starting/running)."""
    handle = open(home_dir() / "server.lock", "a+")  # noqa: SIM115 - kept open on purpose
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return handle
    except OSError:
        handle.close()
        return None


def running_build(server_url: str) -> str:
    try:
        with urllib.request.urlopen(f"{server_url.rstrip('/')}/api/v1/auth/status", timeout=2) as response:
            return (json.loads(response.read()).get("data") or {}).get("build", "")
    except Exception:
        return ""


def restart_if_outdated(server_url: str, wait: float = 40.0) -> bool:
    """A background server started from older code is stopped and started again with this code.
    Returns True when a restart happened. Only our own process (pid file) is ever stopped."""
    from secondme.build_info import BUILD

    if not (is_local(server_url) and is_running(server_url)):
        return False
    build = running_build(server_url)
    pid = running_pid()
    if build == BUILD or pid is None:
        return False
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=15)
        else:
            os.kill(pid, 15)
    except (OSError, subprocess.SubprocessError):
        return False
    deadline = time.monotonic() + 15
    while is_running(server_url) and time.monotonic() < deadline:
        time.sleep(0.3)
    try:
        pid_file().unlink()
    except OSError:
        pass
    return ensure_running(server_url, wait=wait)


def write_pid() -> None:
    pid_file().write_text(str(os.getpid()), encoding="utf-8")


def clear_pid() -> None:
    try:
        if pid_file().read_text(encoding="utf-8").strip() == str(os.getpid()):
            pid_file().unlink()
    except OSError:
        pass


def running_pid() -> int | None:
    try:
        return int(pid_file().read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- start at login

def _quote(arg: str) -> str:
    return f'"{arg}"' if " " in arg or not arg else arg


def _mac_plist() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{MAC_LABEL}.plist"


def _linux_autostart() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / "secondme.desktop"


def autostart_enabled() -> bool:
    if os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
                winreg.QueryValueEx(key, APP_ID)
                return True
        except OSError:
            return False
    if sys.platform == "darwin":
        return _mac_plist().exists()
    return _linux_autostart().exists()


def set_autostart(enabled: bool) -> str:
    """Turn start-at-login on/off for the current user. Returns where it was configured."""
    command = launch_command()
    if os.name == "nt":
        import winreg

        path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_ID, 0, winreg.REG_SZ, " ".join(_quote(a) for a in command))
            else:
                try:
                    winreg.DeleteValue(key, APP_ID)
                except FileNotFoundError:
                    pass
        return rf"HKCU\{path}\{APP_ID}"
    if sys.platform == "darwin":
        plist = _mac_plist()
        if enabled:
            plist.parent.mkdir(parents=True, exist_ok=True)
            args = "".join(f"<string>{a}</string>" for a in command)
            plist.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>'
                f"<key>Label</key><string>{MAC_LABEL}</string><key>ProgramArguments</key><array>{args}</array>"
                "<key>RunAtLoad</key><true/><key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>"
                "</dict></plist>\n", encoding="utf-8")
        elif plist.exists():
            subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)
            plist.unlink()
        return str(plist)
    entry = _linux_autostart()
    if enabled:
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text("[Desktop Entry]\nType=Application\nName=SecondMe\nComment=SecondMe background server\n"
                         f"Exec={' '.join(_quote(a) for a in command)}\nIcon=secondme\nTerminal=false\n"
                         "X-GNOME-Autostart-enabled=true\n", encoding="utf-8")
    elif entry.exists():
        entry.unlink()
    return str(entry)


class BackgroundService:
    """IBackgroundService adapter for the application layer."""

    def __init__(self, port: int, is_server: bool = False):
        self.port = port
        self.available = not is_server

    def status(self) -> dict:
        return {"pid": os.getpid(), "background": STOP_SERVER is not None, "port": RUNNING_PORT or self.port,
                "autostart": autostart_enabled(), "command": " ".join(launch_command())}

    def set_autostart(self, enabled: bool) -> dict:
        set_autostart(enabled)
        return self.status()

    def stop(self) -> bool:
        if STOP_SERVER is None:
            return False
        STOP_SERVER()
        return True
