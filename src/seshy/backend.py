"""Multiplexer backends: tmux (through sesh) and Rex (through the rex CLI).

The backend is chosen by `detect()`:

1. `SESHY_BACKEND=tmux|rex` forces one.
2. `$TMUX` set -> tmux. The innermost multiplexer wins, so tmux running inside
   a Rex pane (which still inherits `$REX_BLOCK`) stays tmux.
3. `$REX_BLOCK` set -> rex.
4. Otherwise tmux, the historical behaviour.

`SESHY_DRY_RUN=1` prints the commands that would change state instead of
running them. Read-only queries still run.
"""

import json
import os
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

SHELL_FLAVOR = "com.superlogical.terminal.shell"
POPUP_BOUNDS = [0.1, 0.15, 0.8, 0.7]  # x, y, w, h: tmux's -w 80% -h 70%
POPUP_HOLD = (
    '"$@"; rc=$?; [ "$rc" -eq 0 ] || [ "$rc" -eq 130 ] || '
    '{ printf "\\n[exit %s] press Enter to close" "$rc"; read -r _; }'
)


@dataclass
class Entry:
    """A session candidate: from sesh.toml, a live session, or zoxide."""

    name: str
    path: str
    source: str  # config | live | zoxide
    startup_command: str = ""


def dry_run() -> bool:
    return os.environ.get("SESHY_DRY_RUN") == "1"


def _run(argv: list[str], mutate: bool = True) -> str:
    """Run argv and return stdout; with dry-run, print mutating commands."""
    if mutate and dry_run():
        print("+ " + shlex.join(argv))
        return ""
    return subprocess.run(argv, check=True, capture_output=True, text=True).stdout


def detect() -> str:
    forced = os.environ.get("SESHY_BACKEND")
    if forced in ("tmux", "rex"):
        return forced
    if os.environ.get("TMUX"):
        return "tmux"
    if os.environ.get("REX_BLOCK"):
        return "rex"
    return "tmux"


class TmuxBackend:
    """Delegates to sesh, which owns tmux sessions, windows and startup scripts."""

    name = "tmux"

    def live(self) -> list[Entry]:
        argv = ["tmux", "list-sessions", "-F", "#{session_name}\t#{session_path}"]
        try:
            out = _run(argv, mutate=False)
        except (subprocess.CalledProcessError, FileNotFoundError):
            return []
        rows = (line.split("\t", 1) for line in out.splitlines() if "\t" in line)
        return [Entry(name, path, "live") for name, path in rows]

    def connect(self, entry: Entry, switch: bool = True) -> None:
        target = entry.path if entry.source == "zoxide" else entry.name
        argv = ["sesh", "connect", target]
        if dry_run():
            print("+ " + shlex.join(argv))
            return
        subprocess.run(argv, check=True, capture_output=True)

    def popup(self, argv: list[str]) -> None:
        popup = ["tmux", "display-popup", "-E", "-w", "80%", "-h", "70%"]
        _run([*popup, shlex.join(argv)])


class RexBackend:
    """Maps seshy's session operations onto Rex sessions, tabs and floating panes.

    | tmux (sesh)             | rex                                         |
    |-------------------------|---------------------------------------------|
    | list-sessions           | rex ls --json                               |
    | new-session -s N -c P   | rex new N -c P --json [-- sh -c CMD]        |
    | switch-client / attach  | rex do session.select session_id=ID         |
    | new-window -n N -c P    | rex window new N -c P --json                |
    | display-popup -E CMD    | rex api call session.new_layer {...}        |
    """

    name = "rex"

    def _sessions(self) -> list[dict]:
        return json.loads(_run(["rex", "ls", "--json"], mutate=False))["sessions"]

    def live(self) -> list[Entry]:
        return [Entry(s["label"], "", "live") for s in self._sessions()]

    def find(self, name: str) -> str | None:
        """Return the id of the session labelled name, if one exists."""
        for s in self._sessions():
            if s.get("label") == name:
                return s["session_id"]
        return None

    def connect(self, entry: Entry, switch: bool = True) -> None:
        sid = self.find(entry.name)
        if sid is None:
            argv = ["rex", "new", entry.name, "--json"]
            if entry.path:
                argv += ["-c", str(Path(entry.path).expanduser())]
            if entry.startup_command:
                keep_shell = entry.startup_command + '; exec "${SHELL:-sh}"'
                argv += ["--", "sh", "-c", keep_shell]
            out = _run(argv)
            sid = json.loads(out)["session_id"] if out else "<new-session-id>"
        if switch:
            # A client action: the Rex app showing this pane switches to the
            # session. It needs Remote Control enabled in that app; set
            # REX_CLIENT to choose an app when several are connected.
            _run(["rex", "do", "session.select", f"session_id={sid}"])

    def open_tab(self, entry: Entry) -> None:
        """Open the entry as a tab in the current session instead of switching."""
        argv = ["rex", "window", "new", entry.name, "--json"]
        if entry.path:
            argv += ["-c", str(Path(entry.path).expanduser())]
        _run(argv)

    def popup(self, argv: list[str]) -> None:
        """Run argv in a floating pane over the active window, like display-popup."""
        whoami = json.loads(_run(["rex", "whoami", "--json"], mutate=False))
        # The floating pane closes when argv exits, so keep it up after a
        # failure (other than a cancelled picker, 130) to show the error.
        command = ["sh", "-c", POPUP_HOLD, "seshy-popup", *argv]
        layout = {
            "block": {
                "flavor": SHELL_FLAVOR,
                "label": "seshy",
                "options": {"command": command},
            }
        }
        args = {
            "session_id": whoami["session_id"],
            "bounds": POPUP_BOUNDS,
            "focus": True,
            "layout": layout,
        }
        _run(["rex", "api", "call", "session.new_layer", json.dumps(args)])


def get_backend() -> TmuxBackend | RexBackend:
    return RexBackend() if detect() == "rex" else TmuxBackend()
