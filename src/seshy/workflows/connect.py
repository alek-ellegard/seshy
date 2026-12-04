"""Connect workflow - pick a session and jump to it through the active backend."""

import os
import shutil
import subprocess
import sys

import click

from ..backend import Entry, RexBackend, get_backend
from ..fzf import fzf_select
from ..toml_ops import get_entries

ZOXIDE_LIMIT = 200
CONFIG_ENV = ("SESH_CONFIG_PATH", "SESHY_CONFIG_PATH", "PATH")


def candidates() -> list[Entry]:
    """Configured sessions, then live sessions, then zoxide dirs, deduped by name."""
    seen: set[str] = set()
    out: list[Entry] = []

    def add(entry: Entry) -> None:
        if entry.name not in seen:
            seen.add(entry.name)
            out.append(entry)

    for e in get_entries():
        add(Entry(e["name"], e["path"], "config", e["startup_command"]))
    for entry in get_backend().live():
        add(entry)
    if shutil.which("zoxide"):
        dirs = subprocess.run(
            ["zoxide", "query", "-l"], capture_output=True, text=True
        ).stdout.splitlines()
        for d in dirs[:ZOXIDE_LIMIT]:
            add(Entry(os.path.basename(d.rstrip("/")) or d, d, "zoxide"))
    return out


def resolve(name: str) -> Entry:
    """Find a candidate by name, or treat name as a directory."""
    for entry in candidates():
        if entry.name == name:
            return entry
    path = os.path.expanduser(name)
    if os.path.isdir(path):
        return Entry(os.path.basename(path.rstrip("/")), path, "zoxide")
    click.echo(f"Unknown session: {name}", err=True)
    sys.exit(1)


def pick() -> Entry:
    entries = candidates()
    labels = [f"{e.name}\t[{e.source}]" for e in entries]
    picked = fzf_select(labels, f"{get_backend().name}> ")
    if not picked:
        sys.exit(130)
    return entries[labels.index(picked)]


def run(name: str | None, tab: bool = False) -> None:
    backend = get_backend()
    entry = resolve(name) if name else pick()
    try:
        if tab and isinstance(backend, RexBackend):
            backend.open_tab(entry)
        else:
            backend.connect(entry)
    except subprocess.CalledProcessError as e:
        detail = (e.stderr or b"").strip()
        if isinstance(detail, bytes):
            detail = detail.decode(errors="replace")
        click.echo(f"{backend.name}: {' '.join(e.cmd)} failed: {detail}", err=True)
        sys.exit(1)


def popup() -> None:
    """Open the picker in a tmux popup or a Rex floating pane."""
    # A Rex floating pane starts with the login environment, not ~/.zshrc, so
    # carry the config paths and an absolute seshy path into it.
    env = [f"{k}={os.environ[k]}" for k in CONFIG_ENV if k in os.environ]
    seshy = shutil.which("seshy") or os.path.abspath(sys.argv[0])
    get_backend().popup(["env", *env, seshy, "connect"])
