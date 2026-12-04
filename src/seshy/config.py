"""Seshy configuration management."""

import os
from pathlib import Path

import tomlkit

CONFIG_PATH = Path(
    os.environ.get("SESHY_CONFIG_PATH")
    or Path.home() / ".config" / "seshy" / "config.toml"
).expanduser()

DEFAULT_ICONS = [
    "💻", "🚀", "🔧", "📦", "🎯", "⚡", "🌟", "🔥", "💡",
    "📊", "🎨", "🏗️", "🧪", "📱", "🌐", "🤖"
]

DEFAULT_BASE_PATHS = [
    "~/code",
    "~/code/work",
    "~/code/personal",
]

DEFAULT_ICON = "💻"

DEFAULT_QUICK_WINDOWS = [
    {"name": "editor", "startup_script": "win-editor-git"},
]


def _ensure_config() -> None:
    """Create config file with defaults if it doesn't exist."""
    if CONFIG_PATH.exists():
        return

    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)

    doc = tomlkit.document()

    icons = tomlkit.table()
    icons.add("list", DEFAULT_ICONS)
    icons.add("default", DEFAULT_ICON)
    doc.add("icons", icons)

    paths = tomlkit.table()
    paths.add("base", DEFAULT_BASE_PATHS)
    doc.add("paths", paths)

    CONFIG_PATH.write_text(tomlkit.dumps(doc))


def _load_config() -> tomlkit.TOMLDocument:
    """Load config from file, creating with defaults if needed."""
    _ensure_config()
    return tomlkit.parse(CONFIG_PATH.read_text())


def get_icons() -> list[str]:
    """Get list of available icons."""
    config = _load_config()
    return list(config.get("icons", {}).get("list", DEFAULT_ICONS))


def get_base_paths() -> list[str]:
    """Get list of base paths for project navigation."""
    config = _load_config()
    return list(config.get("paths", {}).get("base", DEFAULT_BASE_PATHS))


def get_default_icon() -> str:
    """Get default icon for new sessions."""
    config = _load_config()
    return str(config.get("icons", {}).get("default", DEFAULT_ICON))


def get_quick_windows() -> list[dict[str, str]]:
    """Get window definitions for quick mode from config.

    Returns list of {name, startup_script} dicts.
    Defaults to a single "editor" window when not configured.

    Configure in ~/.config/seshy/config.toml to override the default:
        [[quick.windows]]
        name = "editor"
        startup_script = "win-editor-git"
    """
    config = _load_config()
    windows = list(config.get("quick", {}).get("windows", []))
    if not windows:
        return [dict(window) for window in DEFAULT_QUICK_WINDOWS]
    return windows


def get_startup_groups() -> dict[str, list[str]]:
    """Get startup groups mapping group names to session patterns."""
    config = _load_config()
    return dict(config.get("groups", {}))
