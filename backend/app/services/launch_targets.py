"""Allowlisted launch targets. The client starts a launcher. It does not receive a password."""

import re

from app.models.play_app import PlayApp

PROTOCOLS = (
    "steam://",
    "discord://",
    "riotclient://",
    "com.epicgames.launcher://",
)
UNSAFE = set("&|;`$<>\n\r\"'")
PROCESS_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_. -]{0,78}$")


class LaunchTargetError(Exception):
    def __init__(self, detail: str) -> None:
        self.status_code = 422
        self.detail = detail


def validate_launch(app: PlayApp) -> str:
    """Return the target the PC may start. Raise when the tile is not allowed."""
    kind = (app.launch_kind or "protocol").strip().lower()
    if kind == "executable":
        return _executable(app.executable_path or "")
    if kind != "protocol":
        raise LaunchTargetError("Launch kind must be protocol or executable")
    return _protocol(app.launch_uri or "")


def validate_fields(
    *,
    launch_kind: str,
    launch_uri: str,
    executable_path: str | None,
    launch_arguments: str | None,
    working_directory: str | None,
    process_name: str | None,
    account_mode: str,
) -> None:
    kind = launch_kind.strip().lower()
    mode = account_mode.strip().lower()
    if kind not in {"protocol", "executable"}:
        raise LaunchTargetError("Launch kind must be protocol or executable")
    if mode not in {"own", "just_play"}:
        raise LaunchTargetError("Account mode must be own or just_play")
    if process_name:
        if not PROCESS_NAME.match(process_name.strip()):
            raise LaunchTargetError("Process name has characters this PC will not watch")
    for label, value in (("Arguments", launch_arguments), ("Working directory", working_directory)):
        if value and any(char in value for char in UNSAFE):
            raise LaunchTargetError(f"{label} cannot include a shell character")
    if kind == "protocol":
        _protocol(launch_uri)
        return
    if executable_path:
        _executable(executable_path)


def _protocol(uri: str) -> str:
    target = uri.strip()
    if not target.startswith(PROTOCOLS):
        raise LaunchTargetError("That launch target is not allowed")
    if any(char in target for char in UNSAFE):
        raise LaunchTargetError("That launch target is not allowed")
    return target


def _executable(path: str) -> str:
    target = path.strip().strip('"')
    if not target:
        raise LaunchTargetError("That application is not installed on this PC")
    lowered = target.replace("/", "\\").lower()
    name = lowered.split("\\")[-1]
    if name in {"cmd.exe", "powershell.exe", "pwsh.exe", "wscript.exe", "cscript.exe", "cmd", "powershell"}:
        raise LaunchTargetError("That launch target is not allowed")
    if any(char in target for char in UNSAFE) or ".." in target.split("\\") or ".." in target.split("/"):
        raise LaunchTargetError("That launch target is not allowed")
    if not name.endswith(".exe"):
        raise LaunchTargetError("That launch target is not allowed")
    return target
