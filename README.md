# Seshy

CLI for managing [sesh](https://github.com/joshmedeski/sesh) tmux sessions (and Rex sessions, see [Rex backend](#rex-backend)) defined in `~/.config/sesh/sesh.toml`.

## Prerequisites

- [tmux](https://github.com/tmux/tmux)
- [sesh](https://github.com/joshmedeski/sesh) - smart tmux session manager
- [fzf](https://github.com/junegunn/fzf) - fuzzy finder (for interactive selection)
- [nvim](https://neovim.io/) - used by `read` and `update` commands
- [uv](https://docs.astral.sh/uv/) - Python package manager

Optional (used by shell window functions):
- [lazygit](https://github.com/jesseduffield/lazygit)
- [lazydocker](https://github.com/jesseduffield/lazydocker)

## Install

```bash
# One-liner
curl -fsSL https://raw.githubusercontent.com/alek-ellegard/seshy/master/install.sh | bash

# Or clone and install
uv tool install .
```

## Usage

```bash
# List all sessions
seshy list

# Add session interactively
seshy add

# Add session from current directory (quick mode)
seshy add -q

# Open sesh.toml in nvim
seshy read

# Select session and open at that line in nvim
seshy update

# Delete a session (with associated windows)
seshy delete

# Launch all sessions in a group
seshy startup <group>
```

### Rex backend

Seshy also drives [Rex](https://www.superlogical.com/rex/) sessions. The
backend is picked per command:

1. `SESHY_BACKEND=tmux` or `SESHY_BACKEND=rex` forces one.
2. `$TMUX` set: tmux (tmux nested in a Rex pane stays tmux).
3. `$REX_BLOCK` set: Rex.
4. Otherwise tmux.

`seshy backend` prints the choice. `SESHY_DRY_RUN=1` prints the commands that
would change sessions instead of running them.

```bash
seshy connect            # fzf over sesh.toml, live sessions and zoxide dirs
seshy connect dotfiles   # jump to (or create) a session by name
seshy connect --tab seshy  # Rex: open it as a tab in the current session
seshy popup              # the picker in a tmux popup / Rex floating pane
```

Under tmux, `connect` and `startup` call `sesh connect` exactly as before. Under
Rex they map to the `rex` CLI:

| tmux (via sesh)          | Rex                                           |
|--------------------------|-----------------------------------------------|
| `tmux list-sessions`     | `rex ls --json`                               |
| `new-session -s N -c P`  | `rex new N -c P --json [-- sh -c CMD]`        |
| `switch-client` / attach | `rex do session.select session_id=ID`         |
| `new-window -n N -c P`   | `rex window new N -c P --json` (`--tab`)      |
| `display-popup -E CMD`   | `rex api call session.new_layer {...}`        |

Rex sessions are matched by label, so the label is the `name` from sesh.toml.
Switching uses a Rex app action, which needs Remote Control turned on in that
app; set `REX_CLIENT` to choose one when several apps are connected.
`startup <group>` creates the Rex sessions without switching. Not yet mapped:
`[[window]]` layouts and the `startup_script` shell functions below are tmux
only.

### Shell Functions

To enable tmux window management functions (splits, editor layout, etc.):

```bash
# Add to your .zshrc / .bashrc
source "$(seshy shell-path)"
```

## Configuration

Sessions are defined in `~/.config/sesh/sesh.toml`. Seshy preferences (icons, groups, quick-mode windows) live in `~/.config/seshy/config.toml` (auto-created on first use).

To keep these files elsewhere, export `SESH_CONFIG_PATH` for session definitions
and `SESHY_CONFIG_PATH` for Seshy preferences. Both paths support `~` expansion.
Without these variables, the existing default paths are preserved. Configure
Sesh to read the same session file when using an override.

### Startup Groups

Define groups in `~/.config/seshy/config.toml` to launch multiple sessions at once:

```toml
[groups]
work = ["dotfiles*", "project-*"]
```

Then run `seshy startup work`.
