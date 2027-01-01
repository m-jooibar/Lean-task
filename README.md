# Lean Task

A local-first Codex skill for resuming work from checkpoints, selecting models
deliberately, and keeping task context focused. Includes a local dashboard,
project/task picker, provider configuration and Git-based updates.

[راهنمای فارسی](guide-fa.html) · [Git update guide](UPDATE-REPOSITORY.md)

## Features

- Local SQLite checkpoints per project, with task IDs, status and next steps
- Searchable command dashboard and a persistent project/task picker
- Model routing preferences, optional bounded advisors and technical review
- Configurable API providers with explicit preview and approval before sending
- Local Codex usage reports and provider usage metadata
- Git-based updates with file checks, backups and rollback

Model selection depends on the Codex runtime. Percentage targets are planning
hints and do not enforce token quotas. Secret redaction is best effort.

## Install

Python 3.9+ is required. Git is required for updates. Run the installer for
your operating system from the repository root.

```sh
git clone https://github.com/m-jooibar/Lean-task.git
cd Lean-task
```

**Linux**
```sh
bash platforms/linux/install-linux.sh
```

**macOS**
```sh
chmod +x platforms/macos/install-macos.command
./platforms/macos/install-macos.command
```

**Windows** — run `platforms\windows\install-windows.cmd`.

Installers may offer to install Python if needed. Review any system prompts.
The Persian guide opens after installation. Review and trust the installed
Codex hook if you want automatic dashboard startup. Restart Codex to discover
the skill and hook.

## Commands in Codex

| Command | Purpose |
| --- | --- |
| `show last tasks` | Open the project picker with 8 recent tasks per project |
| `show last tasks 20` | Show up to 20 recent tasks per project |
| `resume task TASK_ID` | Resume a specific checkpoint in the current project |
| `open dashboard` | Open the local dashboard |
| `set 6.3 astra low` | Request a model and effort for this task |
| `set goal` | Request a native Goal when supported |
| `code review` | Review the requested code |
| `skip lean-task` | Skip the skill for this task |
| `list providers` | List configured and available providers |
| `lean task update check` | Check the configured Git branch |
| `lean task update` | Install a newer trusted release |
| `lean task update rollback` | Restore the previous installation |

The picker runs locally and remains open for up to one hour. Older projects
whose paths cannot be resolved may need to be opened in Codex before resuming.

## Configure Git updates

Starting with v3.24, installation and rollback through the official updater require the owner’s local Ed25519 key at `~/.lean-task/owner/update-signing-key` and OpenSSH `ssh-keygen`. The private key must never be committed or distributed. Read-only checks remain available to everyone. The local check can be modified by someone controlling their own machine. Enforcing access to release files requires a private repository or authenticated release service. Older updater versions do not enforce this check.

The official repository and `main` branch are built in. No source configuration
is needed. In Codex, run `lean task update` to install a newer release or
`lean task update check` to check without installing.

With the trusted Codex hook enabled, Lean Task checks for releases in the
background at most once per day. A new version is announced in Codex on a
subsequent prompt. Installation remains manual. Use
`lean task update notices off` or `lean task update notices on` to control checks.

The updater reads `update-bundle/lean-task-update.zip`, validates file hashes
and backs up managed files. Restart Codex and the dashboard after updating.
The public HTTPS repository works without a Git source setting. If repository
visibility changes, configure Git authentication on your system. Hashes detect corruption; protect the release branch
from unauthorized writes.

For a trusted alternative, use `lean task update source URL BRANCH`. Use
`lean task update source default` to restore the official source.

## Development and releases

- `dashboard/` contains the Python dashboard, picker, task CLI and updater.
- `skill-source/` contains the canonical skill instructions and metadata.
- `platforms/` contains standalone installers and dashboard launchers.
- `tests/` contains local automated tests.
- `update-bundle/` contains the distributable Git update artifact.

Run tests from the repository root:

```sh
python3 -m unittest discover -s tests
```

For a release, bump `dashboard/lean_task_version.py` and the guide version,
then build the update bundle and optionally the standalone installers:

```sh
python3 scripts/build-update.py VERSION
python3 scripts/build-release.py 3.24
```

Commit the updated `update-bundle/lean-task-update.zip` to the release branch.
See [UPDATE-REPOSITORY.md](UPDATE-REPOSITORY.md) for the release workflow.

## Local data

Task databases, provider configuration and update backups live under
`~/.lean-task/`. API credentials use environment variables or the supported
OS keyring. They should never be committed. The dashboard binds to loopback.
