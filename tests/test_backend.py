"""Backend selection and the Rex command mapping, in dry-run (no Rex server)."""

import json
import subprocess
from unittest.mock import MagicMock, patch

import pytest

from seshy import backend
from seshy.backend import Entry, RexBackend, TmuxBackend, detect, get_backend


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ("SESHY_BACKEND", "TMUX", "REX_BLOCK", "SESHY_DRY_RUN"):
        monkeypatch.delenv(key, raising=False)


def rex_ls(*labels: str) -> str:
    sessions = [{"label": name, "session_id": f"session:{name}"} for name in labels]
    return json.dumps({"sessions": sessions})


def test_detect_defaults_to_tmux():
    assert detect() == "tmux"
    assert isinstance(get_backend(), TmuxBackend)


def test_detect_rex_block(monkeypatch):
    monkeypatch.setenv("REX_BLOCK", "block:x")
    assert detect() == "rex"
    assert isinstance(get_backend(), RexBackend)


def test_detect_tmux_nested_in_rex(monkeypatch):
    monkeypatch.setenv("REX_BLOCK", "block:x")
    monkeypatch.setenv("TMUX", "/tmp/tmux-1000/default,1,0")
    assert detect() == "tmux"


def test_detect_override(monkeypatch):
    monkeypatch.setenv("TMUX", "/tmp/tmux-1000/default,1,0")
    monkeypatch.setenv("SESHY_BACKEND", "rex")
    assert detect() == "rex"


def test_rex_connect_existing_only_selects(monkeypatch, capsys):
    monkeypatch.setenv("SESHY_DRY_RUN", "1")
    with patch.object(backend.subprocess, "run") as sp:
        sp.return_value.stdout = rex_ls("dotfiles")
        RexBackend().connect(Entry("dotfiles", "~/dotfiles", "config"))
    out = capsys.readouterr().out
    assert out == "+ rex do session.select session_id=session:dotfiles\n"


def test_rex_connect_missing_creates_with_command(monkeypatch, capsys):
    monkeypatch.setenv("SESHY_DRY_RUN", "1")
    with patch.object(backend.subprocess, "run") as sp:
        sp.return_value.stdout = rex_ls("other")
        entry = Entry("proj", "/tmp", "config", "nvim")
        RexBackend().connect(entry, switch=False)
    out = capsys.readouterr().out
    assert out.startswith("+ rex new proj --json -c /tmp -- sh -c 'nvim; exec")
    assert "session.select" not in out


def test_rex_connect_real_calls():
    def result(stdout: str) -> MagicMock:
        return MagicMock(stdout=stdout)

    replies = [
        result(rex_ls()),
        result(json.dumps({"session_id": "session:new"})),
        result(""),
    ]
    with patch.object(backend.subprocess, "run", side_effect=replies) as sp:
        RexBackend().connect(Entry("proj", "/tmp", "config"))
    argvs = [c.args[0] for c in sp.call_args_list]
    assert argvs == [
        ["rex", "ls", "--json"],
        ["rex", "new", "proj", "--json", "-c", "/tmp"],
        ["rex", "do", "session.select", "session_id=session:new"],
    ]


def test_rex_open_tab(monkeypatch, capsys):
    monkeypatch.setenv("SESHY_DRY_RUN", "1")
    RexBackend().open_tab(Entry("proj", "/tmp", "config"))
    assert capsys.readouterr().out == "+ rex window new proj --json -c /tmp\n"


def test_rex_popup_layer(monkeypatch, capsys):
    monkeypatch.setenv("SESHY_DRY_RUN", "1")
    with patch.object(backend.subprocess, "run") as sp:
        sp.return_value.stdout = json.dumps({"session_id": "session:me"})
        RexBackend().popup(["seshy", "connect"])
    out = capsys.readouterr().out
    assert out.startswith("+ rex api call session.new_layer ")
    args = json.loads(out.split("session.new_layer ", 1)[1].strip().strip("'"))
    assert args["session_id"] == "session:me"
    command = args["layout"]["block"]["options"]["command"]
    assert command[:2] == ["sh", "-c"]
    assert command[3:] == ["seshy-popup", "seshy", "connect"]


@pytest.mark.parametrize(
    ("argv", "waits"),
    [(["true"], False), (["false"], True), (["sh", "-c", "exit 130"], False)],
)
def test_popup_hold_waits_only_on_failure(argv, waits):
    proc = subprocess.run(
        ["sh", "-c", backend.POPUP_HOLD, "seshy-popup", *argv],
        input="\n",
        capture_output=True,
        text=True,
    )
    assert ("press Enter" in proc.stdout) is waits


def test_tmux_connect_unchanged():
    with patch.object(backend.subprocess, "run") as sp:
        TmuxBackend().connect(Entry("dotfiles", "~/dotfiles", "config"))
    sp.assert_called_once_with(
        ["sesh", "connect", "dotfiles"], check=True, capture_output=True
    )
